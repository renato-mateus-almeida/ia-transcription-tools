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

    def gerar_nota_falso(transcricao, data=None, audio=None, nome_final=None):
        recebido.update(transcricao=transcricao, audio=audio, existia=audio is not None and audio.exists())
        return config.NOTAS / "x.html"

    monkeypatch.setattr(observador, "esperar_copia", lambda a: True)
    monkeypatch.setattr(observador, "transcrever", transcrever_falso)
    monkeypatch.setattr(observador, "gerar_nota", gerar_nota_falso)
    assert observador.processar(arquivo) is True
    assert recebido == {"transcricao": txt, "audio": arquivo, "existia": True}  # áudio ainda em Entrada
    assert (config.PROCESSADOS / "reuniao.mp3").exists() and not arquivo.exists()


def test_observador_passa_o_nome_definitivo_em_processados(pastas, monkeypatch):
    (config.PROCESSADOS / "reuniao.mp3").write_bytes(b"antigo")  # nome já usado: o novo vira reuniao_1.mp3
    arquivo = config.ENTRADA / "reuniao.mp3"
    arquivo.write_bytes(b"audio")
    recebido = {}

    def transcrever_falso(audio):
        txt = config.BRUTAS / "reuniao.txt"
        txt.write_text(TXT_EXEMPLO, encoding="utf-8")
        return txt

    def gerar_nota_falso(transcricao, data=None, audio=None, nome_final=None):
        recebido["nome_final"] = nome_final
        return config.NOTAS / "x.html"

    monkeypatch.setattr(observador, "esperar_copia", lambda a: True)
    monkeypatch.setattr(observador, "transcrever", transcrever_falso)
    monkeypatch.setattr(observador, "gerar_nota", gerar_nota_falso)
    assert observador.processar(arquivo) is True
    assert recebido["nome_final"] == "reuniao_1.mp3"
    assert (config.PROCESSADOS / "reuniao_1.mp3").read_bytes() == b"audio"


def test_gerar_nota_guarda_o_nome_definitivo_mesmo_reaproveitando(txt, claude_falso, monkeypatch):
    monkeypatch.setattr(analise, "duracao_do_audio", lambda audio: 200.0)
    audio = config.ENTRADA / "reuniao.mp3"
    audio.write_bytes(b"audio")
    gerar_nota(txt, data=DATA, audio=audio)  # 1ª vez: sem nome definitivo, fica o de Entrada
    nota = gerar_nota(txt, data=DATA, audio=audio, nome_final="reuniao_1.mp3")
    envelope = json.loads((config.BRUTAS / "reuniao.json").read_text(encoding="utf-8"))
    assert envelope["arquivo_origem"] == "reuniao_1.mp3" and len(claude_falso) == 1
    assert 'src="../Processados/reuniao_1.mp3"' in nota.read_text(encoding="utf-8")
