"""Liga e desliga a gravação de reunião (microfone + áudio do sistema). Chamado pelo atalho Ctrl+Shift+Alt+F7.

Cada chamada alterna: se não está gravando, começa; se está, para. A gravação nasce oculta em
Entrada e só aparece para o observador ao parar. Log em ~/Transcricoes/logs/gravacao.log.

Rodar:  venv\\Scripts\\pythonw.exe gravar.py   (Windows, sem janela)
`--guardiao NOME` é o papel interno do processo que acompanha a gravação (ver gravacao/nucleo.py).
"""

from __future__ import annotations

import logging
import sys

import config
from gravacao import adaptadores_do_sistema
from gravacao.nucleo import Gravador

log = logging.getLogger("gravacao")

PAPEL_DE_GUARDIAO = "--guardiao"


def main() -> int:
    config.criar_pastas()
    configurar_log_da_gravacao()
    gravador = Gravador(adaptadores_do_sistema())
    executar_papel(gravador, sys.argv[1:])
    return 0


def configurar_log_da_gravacao() -> None:
    """Só arquivo: com pythonw não há tela. Dois processos (atalho e guardião) escrevem nele."""
    arquivo = logging.FileHandler(config.LOG_GRAVACAO, encoding="utf-8")
    arquivo.setFormatter(logging.Formatter(config.FORMATO_LOG, config.FORMATO_DATA))
    logging.basicConfig(level=logging.INFO, handlers=[arquivo])
    sys.excepthook = registrar_erro_inesperado


def registrar_erro_inesperado(tipo, erro, rastro) -> None:  # assinatura imposta por sys.excepthook
    log.critical("Erro inesperado na gravação", exc_info=(tipo, erro, rastro))


def executar_papel(gravador: Gravador, argumentos: list[str]) -> None:
    """Guardião, se chamado com --guardiao NOME; senão, o atalho, que alterna a gravação."""
    if argumentos[:1] == [PAPEL_DE_GUARDIAO]:
        gravador.guardar(argumentos[1])
        return
    gravador.alternar()


if __name__ == "__main__":
    sys.exit(main())
