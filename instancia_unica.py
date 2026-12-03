"""Garante um único observador rodando por vez, no Linux e no Windows.

A trava é do sistema operacional (via filelock): se o processo morrer, o sistema a libera sozinho.
O PID de quem segura a trava fica num arquivo à parte, porque no Windows o arquivo travado não pode
ser lido por outro processo.
"""

from __future__ import annotations

import os
from pathlib import Path

from filelock import FileLock, Timeout

NOME_DA_TRAVA = ".observador.lock"
NOME_DO_REGISTRO_DE_PID = ".observador.pid"
PID_DESCONHECIDO = "?"
SEM_ESPERA = 0


class InstanciaUnica:
    """Trava que só um processo consegue segurar por vez, numa pasta compartilhada por todos."""

    def __init__(self, pasta: Path) -> None:
        self._trava = FileLock(pasta / NOME_DA_TRAVA)
        self._registro_de_pid = pasta / NOME_DO_REGISTRO_DE_PID

    def tomar(self) -> bool:
        """True se este processo passou a ser o único a segurar a trava."""
        if not self._conseguiu_travar():
            return False
        self._registrar_este_pid()
        return True

    def pid_de_quem_segura(self) -> str:
        """PID registrado por quem segura a trava, ou "?" se nenhum foi registrado."""
        try:
            return self._registro_de_pid.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return PID_DESCONHECIDO

    def soltar(self) -> None:
        self._trava.release()

    def _conseguiu_travar(self) -> bool:
        try:
            self._trava.acquire(timeout=SEM_ESPERA)
        except Timeout:
            return False
        return True

    def _registrar_este_pid(self) -> None:
        self._registro_de_pid.write_text(str(os.getpid()), encoding="utf-8")
