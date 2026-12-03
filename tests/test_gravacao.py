"""Núcleo da gravação com captura, aviso e guardião falsos (nada aqui grava áudio de verdade)."""

import threading
from datetime import datetime
from pathlib import Path

import pytest

import config
from gravacao import nucleo
from gravacao.nucleo import AdaptadoresDoSistema, Gravador, nome_da_nova_gravacao


class CapturaFalsa:
    """Escreve bytes no destino ao iniciar e "grava" até alguém parar."""

    def __init__(self, conteudo: bytes = b"audio") -> None:
        self.conteudo = conteudo
        self.gravando = False
        self.destinos: list[Path] = []

    def iniciar(self, destino: Path) -> None:
        self.destinos.append(destino)
        destino.write_bytes(self.conteudo)
        self.gravando = True

    def esta_gravando(self) -> bool:
        return self.gravando

    def parar(self) -> None:
        self.gravando = False

    def encerrar_a_forca(self) -> None:
        self.gravando = False


class Sistema:
    """Adaptadores falsos: o guardião roda numa thread (no sistema real, num processo à parte)."""

    def __init__(self, captura: CapturaFalsa) -> None:
        self.captura = captura
        self.avisos: list[str] = []
        self.guardioes: list[threading.Thread] = []

    def adaptadores(self) -> AdaptadoresDoSistema:
        return AdaptadoresDoSistema(captura=self.captura, avisar=self._avisar, lancar_guardiao=self._lancar)

    def esperar_guardioes(self) -> None:
        for guardiao in self.guardioes:
            guardiao.join(timeout=10)

    def _avisar(self, mensagem) -> None:
        self.avisos.append(mensagem.titulo)

    def _lancar(self, nome: str) -> None:
        guardiao = threading.Thread(target=Gravador(self.adaptadores()).guardar, args=(nome,))
        self.guardioes.append(guardiao)
        guardiao.start()


@pytest.fixture
def sistema(pastas, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "GRAVACAO_ESTADO", tmp_path / "estado-gravacao")
    monkeypatch.setattr(config, "GRAVACAO_LIMITE", 3600.0)
    monkeypatch.setattr(nucleo, "ESPERA_PARA_COMECAR", 0.3)
    monkeypatch.setattr(nucleo, "INTERVALO_DE_CONFERENCIA", 0.02)
    monkeypatch.setattr(nucleo, "duracao_do_audio", lambda audio: 75.0)
    return Sistema(CapturaFalsa())


def gravacoes_visiveis() -> list[str]:
    return sorted(p.name for p in config.ENTRADA.glob("reuniao_*.mp3"))


def gravacoes_ocultas() -> list[str]:
    return sorted(p.name for p in config.ENTRADA.glob(".reuniao_*.mp3"))


def test_nome_da_nova_gravacao():
    assert nome_da_nova_gravacao(datetime(2026, 12, 1, 14, 5, 9)) == "reuniao_2026-12-01_140509.mp3"


def test_alternar_inicia_com_nome_oculto_e_depois_para_e_renomeia(sistema):
    Gravador(sistema.adaptadores()).alternar()
    assert sistema.captura.gravando
    assert [p.name for p in sistema.captura.destinos] == gravacoes_ocultas()
    assert gravacoes_visiveis() == []
    assert sistema.avisos == ["🔴 Gravando..."]

    Gravador(sistema.adaptadores()).alternar()
    sistema.esperar_guardioes()
    assert gravacoes_ocultas() == []
    assert gravacoes_visiveis() == [sistema.captura.destinos[0].name[1:]]
    assert sistema.avisos[-1] == "✅ Gravação salva (01:15)"
    assert not config.GRAVACAO_ESTADO.exists()


def test_gravacao_vazia_e_descartada_com_aviso_de_falha(pastas, sistema):
    sistema.captura.conteudo = b""
    Gravador(sistema.adaptadores()).alternar()
    Gravador(sistema.adaptadores()).alternar()
    sistema.esperar_guardioes()
    assert gravacoes_ocultas() == [] and gravacoes_visiveis() == []
    assert sistema.avisos[-1] == "❌ Gravação falhou"


def test_limite_de_duracao_encerra_a_gravacao(sistema, monkeypatch):
    monkeypatch.setattr(config, "GRAVACAO_LIMITE", 0.5)
    Gravador(sistema.adaptadores()).alternar()
    sistema.esperar_guardioes()
    assert not sistema.captura.gravando
    assert len(gravacoes_visiveis()) == 1
    assert sistema.avisos[-1] == "⏹ Limite de gravação atingido (01:15)"


def test_gravacao_orfa_e_recuperada_ao_iniciar(sistema):
    (config.ENTRADA / ".reuniao_2026-11-30_090000.mp3").write_bytes(b"audio antigo")
    Gravador(sistema.adaptadores()).alternar()
    assert "reuniao_2026-11-30_090000.mp3" in gravacoes_visiveis()
    Gravador(sistema.adaptadores()).alternar()
    sistema.esperar_guardioes()


def test_gravacao_interrompida_a_forca_e_recuperada_sem_iniciar_outra(sistema):
    (config.ENTRADA / ".reuniao_2026-11-30_090000.mp3").write_bytes(b"audio antigo")
    config.GRAVACAO_ESTADO.write_text("reuniao_2026-11-30_090000.mp3", encoding="utf-8")
    Gravador(sistema.adaptadores()).alternar()
    assert sistema.guardioes == []
    assert gravacoes_visiveis() == ["reuniao_2026-11-30_090000.mp3"]
    assert not config.GRAVACAO_ESTADO.exists()


def test_pedido_de_parada_antigo_nao_encerra_a_nova_gravacao(sistema):
    nucleo.pedido_de_parada(config.GRAVACAO_ESTADO).touch()
    Gravador(sistema.adaptadores()).alternar()
    assert sistema.captura.gravando
    Gravador(sistema.adaptadores()).alternar()
    sistema.esperar_guardioes()


def test_captura_que_nao_comeca_avisa_a_falha(sistema):
    def falha(destino):
        raise OSError("sem dispositivo de áudio")

    sistema.captura.iniciar = falha
    Gravador(sistema.adaptadores()).alternar()
    sistema.esperar_guardioes()
    assert sistema.avisos == ["❌ Gravação falhou"]
    assert not config.GRAVACAO_ESTADO.exists()
