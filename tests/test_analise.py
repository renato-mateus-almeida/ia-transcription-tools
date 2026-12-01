import json
import logging
import os
import subprocess
import time
from datetime import datetime

import pytest

import analise
import config
from analise import ErroAnalise, _extrair_notas, dados_reaproveitaveis, gerar_dados
from conftest import TXT_EXEMPLO
from notas import ESQUEMA

DATA = datetime(2026, 11, 18, 16, 23)  # quarta-feira


def _saida(**campos) -> str:
    return json.dumps({"subtype": "success", "is_error": False, "result": "", **campos})


def test_extrair_notas_usa_structured_output():
    assert _extrair_notas(_saida(structured_output={"titulo": "t"}), 0) == {"titulo": "t"}


def test_extrair_notas_cai_para_result():
    assert _extrair_notas(_saida(result='{"titulo": "t"}'), 0) == {"titulo": "t"}


@pytest.mark.parametrize("saida,codigo", [
    ("não é json", 0),
    (json.dumps({"is_error": True, "subtype": "error"}), 1),
    (_saida(result="texto solto"), 0),
])
def test_extrair_notas_erro(saida, codigo):
    with pytest.raises(ErroAnalise):
        _extrair_notas(saida, codigo)


def test_chamar_claude_dados_monta_comando_e_entrada(pastas, monkeypatch):
    chamadas = []

    def falso_run(comando, **kwargs):
        chamadas.append((comando, kwargs))
        return subprocess.CompletedProcess(comando, 0, stdout=_saida(structured_output={"titulo": "t"}), stderr="")

    monkeypatch.setattr(analise.subprocess, "run", falso_run)
    assert analise._chamar_claude_dados("[00:00:00] Falante 1: oi", DATA) == {"titulo": "t"}
    comando, kwargs = chamadas[0]
    assert json.loads(comando[comando.index("--json-schema") + 1]) == ESQUEMA
    assert comando[comando.index("--tools") + 1] == ""
    assert comando[comando.index("--system-prompt-file") + 1] == str(config.PROMPT_ARQUIVO)
    assert kwargs["input"] == ("Data da reunião: quarta-feira, 18/11/2026.\n\n"
                               "<transcricao>\n[00:00:00] Falante 1: oi\n</transcricao>\n")
    assert kwargs["cwd"] == config.BASE_DIR and "CLAUDECODE" not in kwargs["env"]
    assert kwargs["encoding"] == "utf-8"  # no Windows o padrão é cp1252 e estraga os acentos


@pytest.fixture
def claude_falso(monkeypatch, bruto_valido):
    """Troca a chamada ao Claude por uma que devolve bruto_valido e conta as chamadas."""
    chamadas = []

    def falso(texto, data):
        chamadas.append(texto)
        return json.loads(json.dumps(bruto_valido))

    monkeypatch.setattr(analise, "_chamar_claude_dados", falso)
    return chamadas


@pytest.fixture
def txt(pastas):
    caminho = config.BRUTAS / "reuniao.txt"
    caminho.write_text(TXT_EXEMPLO, encoding="utf-8")
    return caminho


def test_gerar_dados_reaproveita_e_refaz_quando_preciso(txt, claude_falso, bruto_valido):
    destino = gerar_dados(txt, DATA)
    envelope = json.loads(destino.read_text(encoding="utf-8"))
    assert destino == config.BRUTAS / "reuniao.json" and len(claude_falso) == 1
    assert envelope["versao"] == 1 and envelope["notas"] == bruto_valido
    assert envelope["data_reuniao"] == "2026-11-18T16:23:00"

    gerar_dados(txt, DATA)
    assert len(claude_falso) == 1  # reaproveitou

    antigo = time.time() - 3600
    os.utime(destino, (antigo, antigo))  # .txt refeito depois do .json
    gerar_dados(txt, DATA)
    assert len(claude_falso) == 2

    destino.write_text("{", encoding="utf-8")  # .json corrompido
    gerar_dados(txt, DATA)
    assert len(claude_falso) == 3
    assert json.loads(destino.read_text(encoding="utf-8"))["versao"] == 1


def test_gerar_dados_completa_duracao_e_origem_ao_reaproveitar(txt, claude_falso):
    gerar_dados(txt, DATA)
    destino = gerar_dados(txt, DATA, duracao=2280.0, arquivo_origem="reuniao.mp3")
    envelope = json.loads(destino.read_text(encoding="utf-8"))
    assert len(claude_falso) == 1
    assert envelope["duracao"] == 2280.0 and envelope["arquivo_origem"] == "reuniao.mp3"


def test_dados_reaproveitaveis_rejeita_versao_e_notas_invalidas(txt, claude_falso):
    destino = gerar_dados(txt, DATA)
    envelope = json.loads(destino.read_text(encoding="utf-8"))
    for alterado in ({**envelope, "versao": 2}, {**envelope, "notas": {"titulo": "x"}}):
        destino.write_text(json.dumps(alterado), encoding="utf-8")
        assert dados_reaproveitaveis(txt) is None


def test_gerar_dados_resposta_invalida_vira_erro_e_nao_grava(txt, monkeypatch):
    monkeypatch.setattr(analise, "_chamar_claude_dados", lambda texto, data: {"titulo": "x"})
    with pytest.raises(ErroAnalise):
        gerar_dados(txt, DATA)
    assert txt.exists() and not (config.BRUTAS / "reuniao.json").exists()


def test_gerar_dados_registra_horarios_descartados(txt, monkeypatch, bruto_valido, caplog):
    bruto_valido["decisoes"][0]["momento"] = "00:59:00"  # depois do fim da gravação
    monkeypatch.setattr(analise, "_chamar_claude_dados", lambda texto, data: bruto_valido)
    with caplog.at_level(logging.INFO, logger="analise"):
        gerar_dados(txt, DATA, duracao=200.0)
    assert "1 horário(s) descartado(s): 00:59:00" in caplog.text
