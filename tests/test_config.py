import os
import subprocess
import sys
from pathlib import Path

import pytest

from config import _saida_ou_descarte, caminho_do_claude


def test_sem_tela_a_saida_vira_descarte():
    descarte = _saida_ou_descarte(None)
    assert descarte.name == os.devnull
    descarte.write("barra de progresso")  # não quebra


def test_com_tela_a_saida_continua_a_mesma():
    assert _saida_ou_descarte(sys.__stderr__) is sys.__stderr__


@pytest.mark.skipif(sys.platform != "win32", reason="só o Windows abre janela para programas de console")
def test_no_windows_programas_chamados_rodam_sem_janela():
    processo = subprocess.Popen([sys.executable, "-c", "pass"], creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    processo.wait()
    assert type(processo).__name__ == "_ProcessoSemJanela"


def test_sem_claude_bin_no_linux_usa_o_padrao_do_linux():
    assert caminho_do_claude(None, no_windows=False) == Path("~/.local/bin/claude").expanduser()


def test_sem_claude_bin_no_windows_usa_o_executavel_do_windows():
    assert caminho_do_claude(None, no_windows=True) == Path("~/.local/bin/claude.exe").expanduser()


def test_claude_bin_do_env_vale_nos_dois_sistemas(tmp_path):
    escolhido = str(tmp_path / "meu-claude")
    assert caminho_do_claude(escolhido, no_windows=True) == Path(escolhido)
    assert caminho_do_claude(escolhido, no_windows=False) == Path(escolhido)
