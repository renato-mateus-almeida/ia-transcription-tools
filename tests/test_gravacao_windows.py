import base64

import pytest

pytest.importorskip("pyaudiowpatch")  # só no Windows

from gravacao.nucleo import Mensagem  # noqa: E402
from gravacao.windows import comando_da_notificacao  # noqa: E402


def script_do_comando(comando: list[str]) -> str:
    return base64.b64decode(comando[-1]).decode("utf-16-le")


def test_notificacao_roda_no_powershell_do_windows_sem_perfil():
    comando = comando_da_notificacao(Mensagem("🔴 Gravando...", "Aperte de novo", "media-record"))
    assert comando[0] == "powershell.exe" and "-NoProfile" in comando and comando[-2] == "-EncodedCommand"


def test_notificacao_leva_titulo_e_texto_com_acentos():
    script = script_do_comando(comando_da_notificacao(Mensagem("✅ Gravação salva (01:15)", "reunião.mp3", "")))
    assert "<text>✅ Gravação salva (01:15)</text><text>reunião.mp3</text>" in script


def test_notificacao_escapa_caracteres_especiais():
    script = script_do_comando(comando_da_notificacao(Mensagem("a <b> & 'c'", "x", "")))
    assert "<text>a &lt;b&gt; &amp; &apos;c&apos;</text>" in script
