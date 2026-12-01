from pathlib import Path

from config import caminho_do_claude


def test_sem_claude_bin_no_linux_usa_o_padrao_do_linux():
    assert caminho_do_claude(None, no_windows=False) == Path("~/.local/bin/claude").expanduser()


def test_sem_claude_bin_no_windows_usa_o_executavel_do_windows():
    assert caminho_do_claude(None, no_windows=True) == Path("~/.local/bin/claude.exe").expanduser()


def test_claude_bin_do_env_vale_nos_dois_sistemas(tmp_path):
    escolhido = str(tmp_path / "meu-claude")
    assert caminho_do_claude(escolhido, no_windows=True) == Path(escolhido)
    assert caminho_do_claude(escolhido, no_windows=False) == Path(escolhido)
