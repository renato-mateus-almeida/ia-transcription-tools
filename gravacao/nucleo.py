"""Núcleo da gravação: liga e desliga, nome oculto, entrega ao observador e recuperação.

Não sabe em que sistema está: a captura do áudio, o aviso na tela e o jeito de lançar o guardião
chegam de fora (`AdaptadoresDoSistema`). Dois papéis, em processos separados:

- o atalho chama `Gravador.alternar()`: inicia uma gravação ou pede para parar a que está em andamento;
- o guardião (`Gravador.guardar(nome)`) roda a captura em `Entrada/.nome` (oculto: o observador
  ignora), espera ela terminar e torna o arquivo visível, que é quando o observador o pega.

Pedir para parar é criar um arquivo ao lado do estado, porque o Windows não entrega sinais entre
processos. O guardião segura uma trava enquanto vive: se o processo morrer, o sistema a solta, e o
estado que ficou para trás revela a gravação interrompida.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

from filelock import FileLock, Timeout

import config
from relatorio import duracao_do_audio, formatar_momento

log = logging.getLogger("gravacao")

PREFIXO_OCULTO = "."
PADRAO_DAS_OCULTAS = ".reuniao_*.mp3"
ESPERA_PARA_COMECAR = 1.5         # segundos até conferir se o guardião começou a gravar
ESPERA_PARA_PARAR = 15.0          # segundos que a captura tem para parar antes de ser encerrada à força
INTERVALO_DE_CONFERENCIA = 0.2    # segundos entre conferências do guardião
SEGUNDOS_NUMA_HORA = 3600
SEM_ESPERA = 0


@dataclass(frozen=True)
class Mensagem:
    """Aviso na tela. O ícone é um nome do padrão freedesktop; quem não usa ícones o ignora."""

    titulo: str
    texto: str
    icone: str


@dataclass(frozen=True)
class GravacaoConcluida:
    nome: str
    duracao: str


class Captura(Protocol):
    """Grava o microfone e o áudio do sistema num arquivo, do jeito de cada sistema."""

    def iniciar(self, destino: Path) -> None: ...

    def esta_gravando(self) -> bool: ...

    def parar(self) -> None: ...

    def encerrar_a_forca(self) -> None: ...


@dataclass(frozen=True)
class AdaptadoresDoSistema:
    captura: Captura
    avisar: Callable[[Mensagem], None]
    lancar_guardiao: Callable[[str], None]  # roda guardar(nome) num processo que sobrevive ao atalho


class Gravador:
    def __init__(self, adaptadores: AdaptadoresDoSistema) -> None:
        self._adaptadores = adaptadores
        self._entrada = config.ENTRADA
        self._estado = config.GRAVACAO_ESTADO
        self._pedido_de_parada = pedido_de_parada(config.GRAVACAO_ESTADO)
        self._trava_do_guardiao = FileLock(trava_do_guardiao(config.GRAVACAO_ESTADO))
        self._limite_em_segundos = config.GRAVACAO_LIMITE

    # --- Atalho ---------------------------------------------------------------------------------

    def alternar(self) -> None:
        """Para a gravação em andamento, recupera uma interrompida à força ou inicia uma nova."""
        proxima_acao = self._escolher_proxima_acao()
        proxima_acao()

    def _escolher_proxima_acao(self) -> Callable[[], None]:
        if self._guardiao_vivo():
            return self._pedir_para_parar
        if self._estado.exists():
            return self._recuperar_interrompida
        return self._iniciar

    def _iniciar(self) -> None:
        self._recuperar_orfas()
        nome = nome_da_nova_gravacao(datetime.now())
        log.info("Iniciando gravação %s", nome)
        self._adaptadores.lancar_guardiao(nome)
        time.sleep(ESPERA_PARA_COMECAR)
        self._avisar_se_comecou()

    def _avisar_se_comecou(self) -> None:
        if self._guardiao_vivo():
            self._adaptadores.avisar(mensagem_de_gravando())
            return
        log.error("A gravação não começou (veja as linhas acima)")  # o guardião já avisou da falha

    def _pedir_para_parar(self) -> None:
        log.info("Parando gravação %s", self._nome_em_andamento())
        self._pedido_de_parada.touch()

    def _nome_em_andamento(self) -> str:
        return self._estado.read_text(encoding="utf-8").strip()

    def _recuperar_interrompida(self) -> None:
        log.warning("A gravação anterior foi interrompida à força; recuperando o que foi gravado")
        self._limpar_estado()
        self._recuperar_orfas()

    def _guardiao_vivo(self) -> bool:
        try:
            self._trava_do_guardiao.acquire(timeout=SEM_ESPERA)
        except Timeout:
            return True
        self._trava_do_guardiao.release()
        return False

    # --- Guardião -------------------------------------------------------------------------------

    def guardar(self, nome: str) -> None:
        """Grava em Entrada/.nome até pedirem para parar, a captura cair ou o limite chegar; entrega o arquivo."""
        with self._trava_do_guardiao.acquire(timeout=SEM_ESPERA):
            self._registrar_estado(nome)
            oculto = self._entrada / f"{PREFIXO_OCULTO}{nome}"
            parou_pelo_limite = self._gravar(oculto)
            self._finalizar(oculto, parou_pelo_limite)
            self._limpar_estado()

    def _registrar_estado(self, nome: str) -> None:
        self._pedido_de_parada.unlink(missing_ok=True)  # pedido que sobrou de outra gravação
        self._estado.write_text(nome, encoding="utf-8")

    def _gravar(self, oculto: Path) -> bool:
        """Grava até o fim. True se a gravação parou por ter chegado ao limite de duração."""
        if not self._captura_comecou(oculto):
            return False
        parou_pelo_limite = self._esperar_motivo_para_parar()
        self._encerrar_captura()
        return parou_pelo_limite

    def _captura_comecou(self, oculto: Path) -> bool:
        try:
            self._adaptadores.captura.iniciar(oculto)
        except Exception:
            log.exception("A captura não começou")
            return False
        return True

    def _esperar_motivo_para_parar(self) -> bool:
        """Espera pedirem para parar, a captura cair ou o limite chegar. True se foi o limite."""
        prazo = time.monotonic() + self._limite_em_segundos
        while self._deve_continuar_gravando(prazo):
            time.sleep(INTERVALO_DE_CONFERENCIA)
        return time.monotonic() >= prazo

    def _deve_continuar_gravando(self, prazo: float) -> bool:
        ainda_no_prazo = time.monotonic() < prazo
        captura_ativa = self._adaptadores.captura.esta_gravando()
        return ainda_no_prazo and captura_ativa and self._ninguem_pediu_para_parar()

    def _ninguem_pediu_para_parar(self) -> bool:
        return not self._pedido_de_parada.exists()

    def _encerrar_captura(self) -> None:
        self._adaptadores.captura.parar()
        if not esperar_ate(self._captura_terminou, ESPERA_PARA_PARAR):
            log.warning("A captura não parou em %.0f s; encerrando à força", ESPERA_PARA_PARAR)
            self._adaptadores.captura.encerrar_a_forca()

    def _captura_terminou(self) -> bool:
        return not self._adaptadores.captura.esta_gravando()

    # --- Entrega ao observador ------------------------------------------------------------------

    def _finalizar(self, oculto: Path, parou_pelo_limite: bool) -> None:
        if tem_conteudo(oculto):
            self._entregar_ao_observador(oculto, parou_pelo_limite)
            return
        self._descartar_vazia(oculto)

    def _entregar_ao_observador(self, oculto: Path, parou_pelo_limite: bool) -> None:
        duracao = duracao_legivel(oculto)
        visivel = tornar_visivel(oculto)
        concluida = GravacaoConcluida(nome=visivel.name, duracao=duracao)
        mensagem = mensagem_de_fim(concluida, parou_pelo_limite)
        log.info("%s: %s", mensagem.titulo, concluida.nome)
        self._adaptadores.avisar(mensagem)

    def _descartar_vazia(self, oculto: Path) -> None:
        oculto.unlink(missing_ok=True)
        log.error("Gravação %s vazia: nada foi gravado", oculto.name.removeprefix(PREFIXO_OCULTO))
        self._adaptadores.avisar(mensagem_de_falha())

    def _recuperar_orfas(self) -> None:
        """Gravações ocultas que ficaram para trás (desligamento no meio, processo morto à força)."""
        for oculto in sorted(self._entrada.glob(PADRAO_DAS_OCULTAS)):
            self._recuperar_orfa(oculto)

    def _recuperar_orfa(self, oculto: Path) -> None:
        log.warning("Recuperando gravação órfã: %s", oculto.name)
        self._finalizar(oculto, parou_pelo_limite=False)

    def _limpar_estado(self) -> None:
        self._estado.unlink(missing_ok=True)
        self._pedido_de_parada.unlink(missing_ok=True)


def pedido_de_parada(estado: Path) -> Path:
    return estado.with_name(f"{estado.name}.parar")


def trava_do_guardiao(estado: Path) -> Path:
    return estado.with_name(f"{estado.name}.lock")


def nome_da_nova_gravacao(momento: datetime) -> str:
    return f"reuniao_{momento:%Y-%m-%d_%H%M%S}.mp3"


def tem_conteudo(arquivo: Path) -> bool:
    return arquivo.is_file() and arquivo.stat().st_size > 0


def tornar_visivel(oculto: Path) -> Path:
    """Renomeia (atomicamente) Entrada/.nome para Entrada/nome: é aí que o observador pega o arquivo."""
    visivel = oculto.with_name(oculto.name.removeprefix(PREFIXO_OCULTO))
    return oculto.replace(visivel)


def duracao_legivel(audio: Path) -> str:
    """mm:ss (ou h:mm:ss) do áudio; 00:00 se não der para ler."""
    segundos = duracao_do_audio(audio) or 0
    return formatar_momento(segundos, segundos >= SEGUNDOS_NUMA_HORA)


def esperar_ate(condicao: Callable[[], bool], segundos: float) -> bool:
    """Espera a condição ficar verdadeira por até `segundos`. Diz se ela ficou."""
    prazo = time.monotonic() + segundos
    while not condicao() and time.monotonic() < prazo:
        time.sleep(INTERVALO_DE_CONFERENCIA)
    return condicao()


def mensagem_de_gravando() -> Mensagem:
    return Mensagem("🔴 Gravando...", f"Aperte {config.ATALHO_GRAVACAO} de novo para parar", "media-record")


def mensagem_de_fim(concluida: GravacaoConcluida, parou_pelo_limite: bool) -> Mensagem:
    if parou_pelo_limite:
        return Mensagem(f"⏹ Limite de gravação atingido ({concluida.duracao})",
                        f"{concluida.nome} será transcrita", "media-playback-stop")
    return Mensagem(f"✅ Gravação salva ({concluida.duracao})", f"{concluida.nome} será transcrita",
                    "emblem-ok-symbolic")


def mensagem_de_falha() -> Mensagem:
    return Mensagem("❌ Gravação falhou", f"Nada foi gravado. Veja {config.LOG_GRAVACAO}", "dialog-error")
