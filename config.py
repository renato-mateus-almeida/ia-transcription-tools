"""Configuração central do transcritor: pastas, modelo, extensões aceitas e logs.

Rodar direto (`venv/bin/python config.py`) cria as pastas, configura os logs e
registra a configuração atual. Pode ser executado quantas vezes quiser.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import tempfile
import warnings
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv

PROJETO_DIR = Path(__file__).resolve().parent
load_dotenv(PROJETO_DIR / ".env")

# --- Sem acesso à rede na transcrição -----------------------------------------
# Precisa vir antes de qualquer import de huggingface_hub/pyannote (por isso fica aqui, no topo).
# Depois de instalado, os modelos ficam em ~/.cache/huggingface e nada sai do computador além do
# texto enviado ao `claude -p`. Para baixar modelos de novo (instalação nova ou troca de modelo),
# rode com HF_HUB_OFFLINE=0 (no .env ou na linha de comando).
os.environ.setdefault("HF_HUB_OFFLINE", "1")            # não consultar o Hugging Face por versões novas
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")  # sem telemetria do Hugging Face
os.environ.setdefault("PYANNOTE_METRICS_ENABLED", "0")  # pyannote 4 envia métricas por padrão
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")     # ONNX Runtime (Microsoft) envia telemetria 1DS

# --- Sistema operacional -----------------------------------------------------
# Único ponto do núcleo que pergunta em que sistema está rodando.
NO_WINDOWS = sys.platform == "win32"
# Como conferir o observador em segundo plano: serviço systemd (Linux) ou tarefa do Agendador (Windows).
COMO_CONFERIR_O_SEGUNDO_PLANO = (
    "Get-ScheduledTask -TaskName Transcritor" if NO_WINDOWS else "systemctl --user status transcritor"
)
# Sinais que o sistema entrega para pedir o encerramento do observador. O Windows não manda SIGTERM
# entre processos: lá só chegam Ctrl+C (SIGINT) e Ctrl+Break (SIGBREAK).
SINAIS_DE_ENCERRAMENTO = (
    (signal.SIGINT, signal.SIGBREAK) if NO_WINDOWS else (signal.SIGTERM, signal.SIGINT)
)


# --- Processos sem tela (T22) --------------------------------------------------
# No Windows, o observador (tarefa agendada) e a gravação (atalho) rodam com pythonw, sem tela:
# sys.stdout e sys.stderr ficam None, e cada programa de console chamado (ffmpeg, ffprobe, claude)
# abriria uma janela própria na frente do usuário.
class _ProcessoSemJanela(subprocess.Popen):
    """Todo programa chamado, inclusive pelas bibliotecas (ex.: o ffmpeg do WhisperX), roda sem janela."""

    def __init__(self, *args, **kwargs) -> None:
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        super().__init__(*args, **kwargs)


def _esconder_janelas_dos_programas_chamados() -> None:
    """Troca o Popen do módulo subprocess; subprocess.run e as bibliotecas usam o trocado."""
    if NO_WINDOWS:
        subprocess.Popen = _ProcessoSemJanela


def _saida_ou_descarte(saida):
    """A saída da tela, ou um descarte quando não há tela (bibliotecas que escrevem nela não quebram)."""
    return saida if saida is not None else open(os.devnull, "w", encoding="utf-8")


_esconder_janelas_dos_programas_chamados()
sys.stdout = _saida_ou_descarte(sys.stdout)
sys.stderr = _saida_ou_descarte(sys.stderr)

# --- Pastas (PRD, seção 6) ---------------------------------------------------
# TRANSCRICOES_DIR no .env permite trocar a base (ex.: testes numa pasta temporária).
BASE_DIR = Path(os.getenv("TRANSCRICOES_DIR") or "~/Transcricoes").expanduser()
ENTRADA = BASE_DIR / "Entrada"          # arquivos aguardando processamento
BRUTAS = BASE_DIR / "Brutas"            # transcrições brutas
NOTAS = BASE_DIR / "Notas"              # relatórios finais em HTML
PROCESSADOS = BASE_DIR / "Processados"  # arquivos originais já tratados
LOGS = BASE_DIR / "logs"                # logs do serviço
PASTAS = (ENTRADA, BRUTAS, NOTAS, PROCESSADOS, LOGS)

# --- Gravação (T9, T20) ------------------------------------------------------
# Arquivo que existe enquanto há gravação. No Linux fica em XDG_RUNTIME_DIR (não troque essa variável
# em testes: o PipeWire depende dela; use GRAVACAO_ESTADO). No Windows fica na pasta temporária.
GRAVACAO_ESTADO = Path(
    os.getenv("GRAVACAO_ESTADO")
    or Path(os.getenv("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / "transcritor-gravacao"
)
GRAVACAO_LIMITE = float(os.getenv("GRAVACAO_LIMITE") or 4 * 60 * 60)  # segundos (4 horas)
LOG_GRAVACAO = LOGS / "gravacao.log"
ATALHO_GRAVACAO = "Ctrl+Shift+Alt+F7"

# --- WhisperX (PRD, seção 5) -------------------------------------------------
MODELO = "large-v3"
COMPUTE_TYPE = "float16"
IDIOMA = "pt"
DEVICE = "cuda"
BATCH_SIZE = 16  # reduzir (ex.: 8) se faltar memória na GPU

# --- Extensões aceitas em Entrada --------------------------------------------
EXTENSOES_AUDIO = frozenset({".mp3", ".wav", ".m4a", ".ogg", ".flac", ".opus", ".aac", ".wma"})
EXTENSOES_VIDEO = frozenset({".mp4", ".mkv", ".webm", ".mov", ".avi"})
EXTENSOES_ACEITAS = EXTENSOES_AUDIO | EXTENSOES_VIDEO

# --- Claude Code (T7) --------------------------------------------------------
# Caminho fixo: o segundo plano (systemd ou Agendador de Tarefas) não tem ~/.local/bin no PATH.
CLAUDE_PADRAO_LINUX = "~/.local/bin/claude"
CLAUDE_PADRAO_WINDOWS = "~/.local/bin/claude.exe"  # onde o instalador oficial o coloca


def claude_padrao(no_windows: bool) -> str:
    return CLAUDE_PADRAO_WINDOWS if no_windows else CLAUDE_PADRAO_LINUX


def caminho_do_claude(escolhido_no_env: str | None, no_windows: bool) -> Path:
    """O CLAUDE_BIN do .env, se houver; senão, onde o instalador oficial põe o Claude Code no sistema."""
    return Path(escolhido_no_env or claude_padrao(no_windows)).expanduser()


CLAUDE_BIN = caminho_do_claude(os.getenv("CLAUDE_BIN"), NO_WINDOWS)
CLAUDE_TIMEOUT = int(os.getenv("CLAUDE_TIMEOUT") or 900)  # segundos (15 min)
PROMPT_ARQUIVO = PROJETO_DIR / "prompt.md"

# --- Relatório HTML ------------------------------------------------------------------------------
TEMPLATES = PROJETO_DIR / "templates"
FONTE_RELATORIO = TEMPLATES / "fontes" / "AtkinsonHyperlegibleNext-latin.woff2"  # SIL OFL 1.1

# --- Credenciais (somente via .env; nunca escrever valores aqui) -------------
HF_TOKEN = (os.getenv("HF_TOKEN") or "").strip()

# --- Logs --------------------------------------------------------------------
ARQUIVO_LOG = LOGS / "transcritor.log"
FORMATO_LOG = "%(asctime)s %(levelname)s [%(name)s] %(message)s"
FORMATO_DATA = "%Y-%m-%d %H:%M:%S"
_NOME_HANDLER_ARQUIVO = "transcritor-arquivo"
_NOME_HANDLER_TELA = "transcritor-tela"


class _FormatadorColorido(logging.Formatter):
    """Pinta só o nome do nível (INFO, WARNING, ERROR) com códigos de cor ANSI."""

    CORES = {
        logging.INFO: "\033[94m",      # azul claro
        logging.WARNING: "\033[93m",   # amarelo
        logging.ERROR: "\033[91m",     # vermelho
        logging.CRITICAL: "\033[91m",  # vermelho
    }
    NORMAL = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        cor = self.CORES.get(record.levelno)
        if cor is None:
            return super().format(record)
        original = record.levelname
        record.levelname = f"{cor}{original}{self.NORMAL}"
        try:
            return super().format(record)
        finally:
            record.levelname = original  # o mesmo registro vai sem cor para o arquivo


def _terminal_aceita_cores(fluxo) -> bool:
    """Só colore num terminal de verdade (não em arquivo, pipe ou journalctl)."""
    return (
        getattr(fluxo, "isatty", lambda: False)()
        and os.getenv("NO_COLOR") is None
        and os.getenv("TERM") != "dumb"
    )


# Bibliotecas que só devem aparecer no log com avisos e erros (as nossas linhas já narram as etapas).
# O Lightning força INFO nos loggers de pacote quando é importado (no meio da transcrição, depois
# deste ajuste); os subpacotes "utilities", de onde saem as mensagens, não são tocados e prevalecem.
_BIBLIOTECAS_SO_AVISOS = (
    "whisperx",
    "lightning", "pytorch_lightning", "lightning_fabric",
    "lightning.pytorch.utilities", "lightning.fabric.utilities",
    "pytorch_lightning.utilities", "lightning_fabric.utilities",
)

# Avisos conhecidos e inofensivos (início da mensagem, como regex).
_AVISOS_IGNORADOS = (
    r"TensorFloat-32 \(TF32\) has been disabled",  # pyannote, a cada diarização
    r"std\(\): degrees of freedom is <= 0",        # PyTorch, em trechos curtos de fala
)


class _IgnorarMensagem(logging.Filter):
    """Descarta registros cuja mensagem contém um trecho específico."""

    def __init__(self, trecho: str) -> None:
        super().__init__()
        self.trecho = trecho

    def filter(self, record: logging.LogRecord) -> bool:
        return self.trecho not in record.getMessage()


def _ajustar_bibliotecas() -> None:
    """Faz as bibliotecas usarem o nosso log (formato, cor e arquivo), só com avisos e erros."""
    for nome in _BIBLIOTECAS_SO_AVISOS:
        logger = logging.getLogger(nome)
        logger.setLevel(logging.WARNING)
        logger.propagate = True
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
        # Um handler "vazio" impede o WhisperX de instalar o próprio formato ao ser importado.
        logger.addHandler(logging.NullHandler())

    # Corrida interna do watchdog ao encerrar o observador (inofensiva, mas sai como ERROR).
    inotify = logging.getLogger("watchdog.observers.inotify")
    if not any(isinstance(f, _IgnorarMensagem) for f in inotify.filters):
        inotify.addFilter(_IgnorarMensagem("called when the thread is inactive"))

    for padrao in _AVISOS_IGNORADOS:
        warnings.filterwarnings("ignore", message=padrao)
    # Demais avisos do Python viram uma linha só no log: "WARNING [py.warnings] Categoria: msg".
    warnings.formatwarning = lambda mensagem, categoria, *_args, **_kw: f"{categoria.__name__}: {mensagem}"
    logging.captureWarnings(True)


def relativo(caminho: Path) -> str:
    """Caminho relativo a ~/Transcricoes para mensagens de log (ex.: Brutas/reuniao.txt)."""
    try:
        return str(Path(caminho).relative_to(BASE_DIR))
    except ValueError:
        return str(caminho)


def criar_pastas() -> None:
    """Cria as cinco pastas de trabalho (e a base). Não falha se já existirem."""
    for pasta in PASTAS:
        pasta.mkdir(parents=True, exist_ok=True)


def configurar_logs(nivel: int = logging.INFO) -> None:
    """Envia os logs para ~/Transcricoes/logs/transcritor.log (com rotação) e para a tela.

    Pode ser chamada várias vezes: os handlers só são adicionados uma vez.
    """
    raiz = logging.getLogger()
    raiz.setLevel(nivel)
    nomes = {h.name for h in raiz.handlers}
    formatador = logging.Formatter(FORMATO_LOG, FORMATO_DATA)

    if _NOME_HANDLER_ARQUIVO not in nomes:
        LOGS.mkdir(parents=True, exist_ok=True)
        arquivo = RotatingFileHandler(
            ARQUIVO_LOG, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
        )
        arquivo.set_name(_NOME_HANDLER_ARQUIVO)
        arquivo.setFormatter(formatador)
        raiz.addHandler(arquivo)

    if _NOME_HANDLER_TELA not in nomes:
        tela = logging.StreamHandler(sys.stderr)  # no systemd, vai para o journalctl
        tela.set_name(_NOME_HANDLER_TELA)
        if _terminal_aceita_cores(sys.stderr):
            tela.setFormatter(_FormatadorColorido(FORMATO_LOG, FORMATO_DATA))
        else:
            tela.setFormatter(formatador)
        raiz.addHandler(tela)

    _ajustar_bibliotecas()


def _registrar_configuracao() -> None:
    log = logging.getLogger("config")
    log.info("Pastas prontas em %s", BASE_DIR)
    for pasta in PASTAS:
        log.info("  %-12s %s", pasta.name, pasta)
    log.info("WhisperX: modelo=%s compute_type=%s idioma=%s device=%s",
             MODELO, COMPUTE_TYPE, IDIOMA, DEVICE)
    log.info("Extensões aceitas: %s", " ".join(sorted(EXTENSOES_ACEITAS)))
    if HF_TOKEN:
        log.info("HF_TOKEN: presente no .env (valor não exibido)")
    else:
        log.warning("HF_TOKEN ausente no .env: a diarização não vai funcionar")


if __name__ == "__main__":
    criar_pastas()
    configurar_logs()
    _registrar_configuracao()
