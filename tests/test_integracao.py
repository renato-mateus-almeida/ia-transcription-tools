import json
from datetime import datetime

import pytest

import analise
import config
import observador
from analise import ErroAnalise, gerar_nota
from conftest import TXT_EXEMPLO

DATA = datetime(2026, 11, 18, 16, 23)


@pytest.fixture
def txt(pastas):
    caminho = config.BRUTAS / "reuniao.txt"
    caminho.write_text(TXT_EXEMPLO, encoding="utf-8")
    return caminho


@pytest.fixture
def claude_falso(monkeypatch, bruto_valido):
    chamadas = []

    def falso(texto, data):
        chamadas.append(texto)
        return json.loads(json.dumps(bruto_valido))

    monkeypatch.setattr(analise, "_chamar_claude_dados", falso)
    return chamadas


def test_gerar_nota_cria_html_e_nenhum_md(txt, claude_falso, monkeypatch):
    monkeypatch.setattr(analise, "duracao_do_audio", lambda audio: 2280.0)
    audio = config.ENTRADA / "reuniao.mp3"
    audio.write_bytes(b"audio")
    nota = gerar_nota(txt, data=DATA, audio=audio)
    assert nota.suffix == ".html" and nota.parent == config.NOTAS
    assert nota.name == "2026-11-18_1623_reuniao.html"
    assert not list(config.NOTAS.glob("*.md"))
    assert "38 min" in nota.read_text(encoding="utf-8")
    assert json.loads((config.BRUTAS / "reuniao.json").read_text(encoding="utf-8"))["arquivo_origem"] == "reuniao.mp3"


def test_falha_ao_montar_html_vira_erro_e_reaproveita_os_dados(txt, claude_falso, monkeypatch):
    real = analise.gerar_html
    falhas = []

    def quebra_uma_vez(dados):
        if not falhas:
            falhas.append(dados)
            raise OSError("disco cheio")
        return real(dados)

    monkeypatch.setattr(analise, "gerar_html", quebra_uma_vez)
    with pytest.raises(ErroAnalise):
        gerar_nota(txt, data=DATA)
    assert txt.exists() and not list(config.NOTAS.iterdir())
    assert gerar_nota(txt, data=DATA).suffix == ".html"
    assert len(claude_falso) == 1  # a 2ª tentativa reaproveitou os dados, sem chamar o Claude


def test_observador_passa_o_audio(pastas, monkeypatch):
    arquivo = config.ENTRADA / "reuniao.mp3"
    arquivo.write_bytes(b"audio")
    txt = config.BRUTAS / "reuniao.txt"
    recebido = {}

    def transcrever_falso(audio):
        txt.write_text(TXT_EXEMPLO, encoding="utf-8")
        return txt

    def gerar_nota_falso(transcricao, data=None, audio=None):
        recebido.update(transcricao=transcricao, audio=audio, existia=audio is not None and audio.exists())
        return config.NOTAS / "x.html"

    monkeypatch.setattr(observador, "esperar_copia", lambda a: True)
    monkeypatch.setattr(observador, "transcrever", transcrever_falso)
    monkeypatch.setattr(observador, "gerar_nota", gerar_nota_falso)
    assert observador.processar(arquivo) is True
    assert recebido == {"transcricao": txt, "audio": arquivo, "existia": True}  # áudio ainda em Entrada
    assert (config.PROCESSADOS / "reuniao.mp3").exists() and not arquivo.exists()
