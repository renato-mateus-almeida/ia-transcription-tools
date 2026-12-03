"""Análise com o Claude: transforma uma transcrição bruta no relatório HTML da reunião.

`gerar_dados` chama o `claude -p --json-schema` sem ferramentas, com o prompt.md como system prompt,
a partir de ~/Transcricoes (fora do repositório, para não carregar o CLAUDE.md do projeto). A resposta
é validada e guardada em Brutas/<nome>.json, reaproveitado nas próximas vezes. `gerar_nota` junta a
duração do áudio, os dados e o template e grava Notas/AAAA-MM-DD_HHMM_nome.html.
Em caso de falha, registra no log, mantém a transcrição bruta e lança ErroAnalise.

Teste avulso:  venv/bin/python analise.py <transcrição .txt> [--audio ARQUIVO] [--dados]
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import config
from falas import Fala, ler_falas
from notas import ESQUEMA, ajustar_momento, normalizar_notas
from relatorio import duracao_do_audio, gerar_html

log = logging.getLogger("analise")

VERSAO_DADOS = 1
_DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")

class ErroAnalise(RuntimeError):
    """Falha ao gerar o relatório (a transcrição bruta é mantida)."""


def _ambiente_limpo() -> dict[str, str]:
    """Remove variáveis herdadas de uma sessão do Claude Code (armadilha da T7 no CLAUDE.md)."""
    return {k: v for k, v in os.environ.items() if k != "CLAUDECODE" and not k.startswith("CLAUDE_CODE_")}


# --- Dados estruturados -----------------------------------------------------------------------------

def _extrair_notas(saida: str, codigo: int) -> dict:
    """Dados da reunião a partir da saída JSON da CLI: `structured_output` ou, na falta, `result`."""
    try:
        resposta = json.loads(saida)
    except json.JSONDecodeError:
        raise ErroAnalise(f"claude -p falhou (código {codigo}): {saida.strip()[:500]}") from None
    if codigo != 0 or not isinstance(resposta, dict) or resposta.get("is_error") \
            or resposta.get("subtype") != "success":
        detalhe = resposta.get("result") if isinstance(resposta, dict) else resposta
        subtipo = resposta.get("subtype") if isinstance(resposta, dict) else None
        raise ErroAnalise(f"claude -p retornou erro (código {codigo}, {subtipo}): {str(detalhe)[:500]}")
    dados = resposta.get("structured_output")
    if not isinstance(dados, dict):
        try:
            dados = json.loads(resposta.get("result") or "")
        except json.JSONDecodeError:
            dados = None
    if not isinstance(dados, dict):
        raise ErroAnalise(f"claude -p não devolveu dados estruturados: {str(resposta.get('result'))[:500]}")
    return dados


def _chamar_claude_dados(texto: str, data: datetime) -> dict:
    comando = [
        str(config.CLAUDE_BIN), "-p",
        "--system-prompt-file", str(config.PROMPT_ARQUIVO),
        "--tools", "",                # nenhuma ferramenta: só lê o texto e responde
        "--strict-mcp-config",        # não carrega conectores MCP do usuário
        "--no-session-persistence",   # não grava a conversa (dados sensíveis) em disco
        "--output-format", "json",
        "--json-schema", json.dumps(ESQUEMA, ensure_ascii=False),  # resposta chega em structured_output
    ]
    # A data vai junto para converter prazos relativos ("até sexta"); a transcrição via stdin.
    entrada = (f"Data da reunião: {_DIAS[data.weekday()]}, {data:%d/%m/%Y}.\n\n"
               f"<transcricao>\n{texto}\n</transcricao>\n")
    try:
        proc = subprocess.run(
            comando, input=entrada, capture_output=True, text=True, encoding="utf-8",
            timeout=config.CLAUDE_TIMEOUT, cwd=config.BASE_DIR, env=_ambiente_limpo(),
        )
    except subprocess.TimeoutExpired:
        raise ErroAnalise(f"claude -p excedeu o timeout de {config.CLAUDE_TIMEOUT}s") from None
    except OSError as e:
        raise ErroAnalise(f"não foi possível executar {config.CLAUDE_BIN}: {e}") from e
    return _extrair_notas(proc.stdout or proc.stderr, proc.returncode)


def caminho_dos_dados(transcricao: Path) -> Path:
    return config.BRUTAS / f"{Path(transcricao).stem}.json"


def dados_reaproveitaveis(transcricao: Path) -> dict | None:
    """Envelope do .json se ele for válido e mais novo que o .txt; senão None (o Claude é chamado de novo)."""
    transcricao = Path(transcricao)
    caminho = caminho_dos_dados(transcricao)
    try:
        if caminho.stat().st_mtime < transcricao.stat().st_mtime:
            return None
        envelope = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(envelope, dict) or envelope.get("versao") != VERSAO_DADOS:
            raise ValueError(f"versão {envelope.get('versao') if isinstance(envelope, dict) else '?'}")
        falas = ler_falas(transcricao.read_text(encoding="utf-8"))
        normalizar_notas(envelope.get("notas"), falas, datetime.fromisoformat(envelope["data_reuniao"]))
        return envelope
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("Dados de %s inválidos (%s); o Claude será chamado de novo", caminho.name, e)
        return None


def _gravar_envelope(caminho: Path, envelope: dict) -> None:
    temporario = caminho.with_suffix(".json.tmp")
    temporario.write_text(json.dumps(envelope, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporario.replace(caminho)  # grava inteiro ou nada


def _horarios_descartados(bruto: dict, falas: list[Fala], duracao: float | None) -> list[str]:
    """Horários que o Claude informou mas que não apontam para nenhuma fala (o item fica sem link)."""
    descartados = []
    for secao in ("tarefas", "pontos_tecnicos", "decisoes", "duvidas"):
        for item in bruto.get(secao, []):
            momento = item.get("momento")
            if momento and ajustar_momento(momento, falas, duracao) is None:
                descartados.append(momento)
    return descartados


def gerar_dados(transcricao: Path, data: datetime | None = None, duracao: float | None = None,
                arquivo_origem: str | None = None) -> Path:
    """Gera (ou reaproveita) Brutas/<nome>.json com os dados validados da reunião. Retorna o caminho."""
    transcricao = Path(transcricao)
    data = data or datetime.fromtimestamp(transcricao.stat().st_mtime)
    config.criar_pastas()
    destino = caminho_dos_dados(transcricao)

    envelope = dados_reaproveitaveis(transcricao)
    if envelope is not None:
        log.info("Reaproveitando dados existentes: %s", config.relativo(destino))
        mudancas = {}
        if duracao is not None and envelope.get("duracao") is None:
            mudancas["duracao"] = duracao
        if arquivo_origem and envelope.get("arquivo_origem") != arquivo_origem:
            mudancas["arquivo_origem"] = arquivo_origem  # nome definitivo em Processados
        if mudancas:
            _gravar_envelope(destino, {**envelope, **mudancas})
        return destino

    inicio = time.monotonic()
    log.info("Gerando dados de %s com claude -p", transcricao.name)
    try:
        texto = transcricao.read_text(encoding="utf-8").strip()
        if not texto:
            raise ErroAnalise("transcrição vazia")
        falas = ler_falas(texto)
        bruto = _chamar_claude_dados(texto, data)
        try:
            notas = normalizar_notas(bruto, falas, data, duracao)
        except ValueError as e:
            raise ErroAnalise(f"resposta fora do formato: {e}") from None
    except ErroAnalise as e:
        log.error("Falha ao gerar os dados de %s: %s (transcrição mantida em %s)",
                  transcricao.name, e, config.relativo(transcricao))
        raise

    descartados = _horarios_descartados(bruto, falas, duracao)
    log.info("Dados: %d tarefa(s), %d ponto(s) técnico(s), %d decisão(ões), %d dúvida(s); %d horário(s) "
             "descartado(s)%s", len(notas.tarefas), len(notas.pontos_tecnicos), len(notas.decisoes),
             len(notas.duvidas), len(descartados), f": {', '.join(descartados)}" if descartados else "")
    _gravar_envelope(destino, {
        "versao": VERSAO_DADOS,
        "data_reuniao": data.isoformat(timespec="seconds"),
        "duracao": duracao,
        "arquivo_origem": arquivo_origem,
        "notas": bruto,  # como vieram do Claude; a normalização é refeita ao montar o relatório
    })
    log.info("Dados salvos em %s (%.0fs)", config.relativo(destino), time.monotonic() - inicio)
    return destino


def gerar_nota(transcricao: Path, data: datetime | None = None, audio: Path | None = None,
               nome_final: str | None = None) -> Path:
    """Gera Notas/AAAA-MM-DD_HHMM_nome.html a partir da transcrição. Retorna o caminho do relatório.

    `data` é a data da reunião (no observador, a hora da gravação); por padrão, a do .txt. `audio`
    (ainda em Entrada) dá a duração exata; `nome_final` é o nome que ele terá em Processados, usado
    pelo player do relatório (por padrão, o nome atual do áudio).
    """
    transcricao = Path(transcricao)
    duracao = duracao_do_audio(audio) if audio else None
    dados = gerar_dados(transcricao, data, duracao, nome_final or (audio.name if audio else None))
    try:
        relatorio = gerar_html(dados)
    except (OSError, ValueError, KeyError) as e:
        log.error("Falha ao montar o relatório de %s: %s (dados mantidos em %s)",
                  transcricao.name, e, config.relativo(dados))
        raise ErroAnalise(f"relatório não gerado: {e}") from e
    log.info("Relatório salvo em %s", config.relativo(relatorio))
    return relatorio


if __name__ == "__main__":
    import argparse

    config.configurar_logs()
    parser = argparse.ArgumentParser(description="Gera o relatório HTML (ou só os dados) de uma transcrição.")
    parser.add_argument("transcricao", type=Path, help="transcrição .txt")
    parser.add_argument("--audio", type=Path, help="áudio de origem (para a duração exata)")
    parser.add_argument("--dados", action="store_true", help="só gera Brutas/<nome>.json")
    args = parser.parse_args()
    entrada = args.transcricao.expanduser()
    if not entrada.is_file():
        sys.exit(f"Arquivo não encontrado: {entrada}")
    audio = args.audio.expanduser() if args.audio else None
    try:
        print(gerar_dados(entrada) if args.dados else gerar_nota(entrada, audio=audio))
    except ErroAnalise:
        sys.exit(1)
