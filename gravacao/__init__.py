"""Gravação de reuniões: núcleo independente do sistema e um adaptador de captura por sistema."""

from __future__ import annotations

import config
from gravacao.nucleo import AdaptadoresDoSistema


def adaptadores_do_sistema() -> AdaptadoresDoSistema:
    """Único ponto que escolhe a captura, o aviso e o lançador do guardião pelo sistema."""
    if config.NO_WINDOWS:
        from gravacao import windows
        return windows.adaptadores()
    from gravacao import linux  # tarefa 10; até lá o Linux grava com o gravar.sh
    return linux.adaptadores()
