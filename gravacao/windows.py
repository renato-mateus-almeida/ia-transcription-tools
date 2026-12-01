"""Captura do Windows: microfone padrão + áudio da saída padrão (loopback WASAPI, via PyAudioWPatch).

As duas fontes são misturadas em Python (`gravacao.mistura`) e entregues ao ffmpeg, que grava o MP3
oculto aos poucos, como no Linux: se o computador cair no meio, o que foi gravado até ali toca. Os
dispositivos são os padrões do momento em que a gravação começa (nunca nomes fixos).
"""

from __future__ import annotations

import base64
import contextlib
import logging
import subprocess
import sys
import threading
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import pyaudiowpatch as pyaudio

import config
from gravacao.mistura import AudioDoSistema, NivelamentoDoSistema, misturar, para_mono
from gravacao.nucleo import AdaptadoresDoSistema, Mensagem

log = logging.getLogger("gravacao")

MILISSEGUNDOS_POR_BLOCO = 100
MILISSEGUNDOS_POR_SEGUNDO = 1000
GRAVAR = config.PROJETO_DIR / "gravar.py"
# Processo sem console, fora do grupo do atalho: continua gravando depois que o atalho termina.
PROCESSO_INDEPENDENTE = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
# As notificações precisam de um "aplicativo" registrado; o do próprio PowerShell existe em todo Windows.
APLICATIVO_DA_NOTIFICACAO = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
CARREGAR_NOTIFICACOES = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
    "ContentType = WindowsRuntime] | Out-Null\n"
    "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null\n"
)


def adaptadores() -> AdaptadoresDoSistema:
    return AdaptadoresDoSistema(captura=CapturaWindows(), avisar=mostrar_notificacao, lancar_guardiao=lancar_guardiao)


def lancar_guardiao(nome: str) -> None:
    """Roda `gravar.py --guardiao nome` com o mesmo Python (pythonw, no atalho), num processo à parte."""
    subprocess.Popen([sys.executable, str(GRAVAR), "--guardiao", nome], creationflags=PROCESSO_INDEPENDENTE,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mostrar_notificacao(mensagem: Mensagem) -> None:
    """Notificação do Windows (canto da tela), sem esperar: o PowerShell leva cerca de 1 s para abrir."""
    log.info("Aviso: %s | %s", mensagem.titulo, mensagem.texto)
    subprocess.Popen(comando_da_notificacao(mensagem), creationflags=subprocess.CREATE_NO_WINDOW,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def comando_da_notificacao(mensagem: Mensagem) -> list[str]:
    """PowerShell 5.1 (o único com acesso às notificações do Windows), com o script codificado.

    Codificado em base64 (UTF-16): sem problemas de aspas nem de acentos na linha de comando.
    """
    script = script_da_notificacao(mensagem)
    codificado = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado]


def script_da_notificacao(mensagem: Mensagem) -> str:
    xml = (f'<toast><visual><binding template="ToastGeneric"><text>{texto_para_xml(mensagem.titulo)}</text>'
           f"<text>{texto_para_xml(mensagem.texto)}</text></binding></visual></toast>")
    return (f"{CARREGAR_NOTIFICACOES}"
            f"$xml = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
            f"$xml.LoadXml('{xml}')\n"
            f"$notificacao = [Windows.UI.Notifications.ToastNotification]::new($xml)\n"
            f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
            f"'{APLICATIVO_DA_NOTIFICACAO}').Show($notificacao)\n")


def texto_para_xml(texto: str) -> str:
    """Escapa < > & e aspas simples (o XML vai entre aspas simples no script)."""
    return xml_escape(texto, {"'": "&apos;"})


class FontesDeAudio:
    """Microfone e áudio do sistema abertos juntos, entregando blocos já misturados."""

    def __init__(self) -> None:
        self._audio = pyaudio.PyAudio()
        microfone = microfone_padrao(self._audio)
        saida = self._audio.get_default_wasapi_loopback()
        self.taxa = int(microfone["defaultSampleRate"])
        self._quadros_por_bloco = self.taxa * MILISSEGUNDOS_POR_BLOCO // MILISSEGUNDOS_POR_SEGUNDO
        self._canais_do_microfone = microfone["maxInputChannels"]
        self._canais_da_saida = saida["maxInputChannels"]
        self._sistema = AudioDoSistema(int(saida["defaultSampleRate"]), self.taxa)
        self._nivelamento = NivelamentoDoSistema()
        self._fluxo_do_microfone = self._abrir_microfone(microfone)
        self._fluxo_da_saida = self._abrir_saida(saida)
        log.info("Microfone: %s | sistema: %s", microfone["name"], saida["name"])

    def ler_bloco_misturado(self) -> bytes:
        """Espera o próximo bloco do microfone e o devolve somado ao áudio do sistema do mesmo trecho."""
        bruto = self._fluxo_do_microfone.read(self._quadros_por_bloco, exception_on_overflow=False)
        microfone = para_mono(bruto, self._canais_do_microfone)
        sistema = self._nivelamento.nivelar(self._sistema.retirar(len(microfone)))
        return misturar(microfone, sistema)

    def fechar(self) -> None:
        self._fluxo_do_microfone.close()
        self._fluxo_da_saida.close()
        self._audio.terminate()

    def _abrir_microfone(self, microfone: dict):
        return self._audio.open(format=pyaudio.paInt16, channels=self._canais_do_microfone, rate=self.taxa,
                                input=True, input_device_index=microfone["index"],
                                frames_per_buffer=self._quadros_por_bloco)

    def _abrir_saida(self, saida: dict):
        return self._audio.open(format=pyaudio.paInt16, channels=self._canais_da_saida,
                                rate=int(saida["defaultSampleRate"]), input=True,
                                input_device_index=saida["index"], stream_callback=self._receber_da_saida)

    def _receber_da_saida(self, bruto, quadros, horario, situacao):  # assinatura imposta pelo PyAudio
        self._sistema.guardar(para_mono(bruto, self._canais_da_saida))
        return None, pyaudio.paContinue


class CapturaWindows:
    """Captura (ver `gravacao.nucleo.Captura`) que roda dentro do processo guardião."""

    def iniciar(self, destino: Path) -> None:
        self._fontes = FontesDeAudio()
        self._ffmpeg = iniciar_ffmpeg(comando_do_ffmpeg(self._fontes.taxa, destino))
        self._pedido_de_parada = threading.Event()
        self._misturador = threading.Thread(target=self._entregar_ao_ffmpeg, name="misturador", daemon=True)
        self._misturador.start()

    def esta_gravando(self) -> bool:
        return self._misturador.is_alive() or self._ffmpeg.poll() is None

    def parar(self) -> None:
        self._pedido_de_parada.set()

    def encerrar_a_forca(self) -> None:
        self._ffmpeg.kill()

    def _entregar_ao_ffmpeg(self) -> None:
        """Manda blocos misturados ao ffmpeg até pedirem para parar; ao sair, o ffmpeg fecha o MP3."""
        try:
            self._enviar_blocos_ate_pedirem_para_parar()
        except Exception:
            log.exception("A captura parou com erro")
        finally:
            self._fontes.fechar()
            fechar_entrada_do_ffmpeg(self._ffmpeg)

    def _enviar_blocos_ate_pedirem_para_parar(self) -> None:
        while not self._pedido_de_parada.is_set():
            self._ffmpeg.stdin.write(self._fontes.ler_bloco_misturado())


def microfone_padrao(audio: pyaudio.PyAudio) -> dict:
    wasapi = audio.get_host_api_info_by_type(pyaudio.paWASAPI)
    return audio.get_device_info_by_index(wasapi["defaultInputDevice"])


def comando_do_ffmpeg(taxa: int, destino: Path) -> list[str]:
    """Áudio cru de 16 bits e um canal pela entrada padrão; MP3 mono 16 kHz 64 kbps (igual ao Linux)."""
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "s16le", "-ar", str(taxa), "-ac", "1", "-i", "pipe:0",
            "-ac", "1", "-ar", "16000", "-c:a", "libmp3lame", "-b:a", "64k", str(destino)]


def iniciar_ffmpeg(comando: list[str]) -> subprocess.Popen:
    """Sem janela de console (o atalho roda com pythonw) e com os erros no log da gravação."""
    with config.LOG_GRAVACAO.open("a", encoding="utf-8") as log_da_gravacao:
        return subprocess.Popen(comando, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=log_da_gravacao, creationflags=subprocess.CREATE_NO_WINDOW)


def fechar_entrada_do_ffmpeg(ffmpeg: subprocess.Popen) -> None:
    with contextlib.suppress(OSError):  # o ffmpeg pode já ter saído (erro ou encerramento à força)
        ffmpeg.stdin.close()
