"""Relatório HTML da reunião: cálculos (duração, falantes, barra, marcas de tempo) e renderização.

Os números vêm das falas da transcrição e da duração do áudio, sem custo do Claude. O HTML sai de
templates/relatorio.html.j2 num arquivo único, com CSS, fonte e JS embutidos (abre sem internet).

Regerar um relatório sem chamar o Claude:  venv/bin/python relatorio.py Brutas/<nome>.json
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined

import config
from falas import Fala, ler_falas
from notas import Notas, normalizar_notas

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro")

CORES = 8  # cores de falante; a partir do 9º elas se repetem
DESCONHECIDO = "Falante ?"


@dataclass
class Falante:
    rotulo: str
    nome: str | None
    cor: int  # 0 a 7; -1 para "Falante ?"
    segundos: float
    pct: int


@dataclass
class Segmento:
    cor: int
    inicio_pct: float
    largura_pct: float
    titulo: str  # texto do tooltip: "Ana (Falante 1), de 01:30 a 02:00"


def duracao_do_audio(audio: Path) -> float | None:
    """Duração em segundos lida com o ffprobe (vem com o ffmpeg); None se não der para ler."""
    try:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio)],
            capture_output=True, text=True, encoding="utf-8", check=True, timeout=60,
        )
        duracao = float(proc.stdout.strip())
    except (subprocess.SubprocessError, OSError, ValueError):
        return None
    return duracao if duracao > 0 else None


def porcentagens(valores: list[float]) -> list[int]:
    """Porcentagens inteiras que somam 100 (método dos maiores restos)."""
    total = sum(valores)
    if total <= 0:
        return [0] * len(valores)
    exatas = [v * 100 / total for v in valores]
    inteiras = [int(e) for e in exatas]
    sobra = 100 - sum(inteiras)
    for i in sorted(range(len(valores)), key=lambda i: exatas[i] - inteiras[i], reverse=True)[:sobra]:
        inteiras[i] += 1
    return inteiras


def formatar_momento(segundos: int, longa: bool) -> str:
    """mm:ss em gravações de menos de 1 h; h:mm:ss nas mais longas."""
    segundos = int(segundos)
    h, m, s = segundos // 3600, segundos % 3600 // 60, segundos % 60
    return f"{h}:{m:02d}:{s:02d}" if longa else f"{h * 60 + m:02d}:{s:02d}"


def nome_exibido(rotulo: str, nomes: dict[str, str]) -> str:
    """'Ana (Falante 1)' quando o nome é conhecido; senão o próprio rótulo."""
    nome = nomes.get(rotulo)
    return f"{nome} ({rotulo})" if nome else rotulo


def montar_falantes(falas: list[Fala], duracao: float | None,
                    nomes: dict[str, str]) -> tuple[list[Falante], list[Segmento], float]:
    """Falantes (ordem da primeira fala), segmentos da barra e a duração efetiva usada."""
    if not falas:
        return [], [], float(duracao or 0.0)

    ultima = falas[-1].inicio
    if duracao is None or duracao <= ultima:
        # Sem duração do áudio: a última fala recebe a média das anteriores (mínimo 1 s).
        anteriores = [b.inicio - a.inicio for a, b in zip(falas, falas[1:])]
        media = sum(anteriores) / len(anteriores) if anteriores else 1.0
        duracao_efetiva = ultima + max(media, 1.0)
    else:
        duracao_efetiva = float(duracao)
    longa = duracao_efetiva >= 3600

    falantes: dict[str, Falante] = {}
    segmentos = []
    proxima_cor = 0
    fins = [f.inicio for f in falas[1:]] + [duracao_efetiva]
    for fala, fim in zip(falas, fins):
        if fala.rotulo not in falantes:
            if fala.rotulo == DESCONHECIDO:
                cor = -1
            else:
                cor, proxima_cor = proxima_cor % CORES, proxima_cor + 1
            falantes[fala.rotulo] = Falante(fala.rotulo, nomes.get(fala.rotulo), cor, 0.0, 0)
        falante = falantes[fala.rotulo]
        falante.segundos += fim - fala.inicio
        segmentos.append(Segmento(
            falante.cor,
            fala.inicio / duracao_efetiva * 100,
            (fim - fala.inicio) / duracao_efetiva * 100,
            f"{nome_exibido(fala.rotulo, nomes)}, de {formatar_momento(fala.inicio, longa)} a "
            f"{formatar_momento(fim, longa)}",
        ))

    lista = list(falantes.values())
    for falante, pct in zip(lista, porcentagens([f.segundos for f in lista])):
        falante.pct = pct
    return lista, segmentos, duracao_efetiva


def _rotulo_de_tempo(segundos: float) -> str:
    if segundos < 60:
        return f"{round(segundos)} s"
    minutos = round(segundos / 60)
    h, m = divmod(minutos, 60)
    if h == 0:
        return f"{m} min"
    return f"{h} h" if m == 0 else f"{h} h {m:02d}"


def marcas_de_tempo(duracao: float) -> list[tuple[float, str]]:
    """Marcas da barra (posição em %, rótulo) em intervalos redondos, mais a marca final."""
    if duracao <= 0:
        return []
    intervalo = next((m * 60 for m in (5, 10, 15, 30, 60) if duracao / (m * 60) <= 5), 3600)
    marcas = []
    t = 0
    while t < duracao:
        marcas.append((t / duracao * 100, "0" if t == 0 else _rotulo_de_tempo(t)))
        t += intervalo
    if len(marcas) > 1 and 100 - marcas[-1][0] < 8:  # colada na marca final
        marcas.pop()
    marcas.append((100.0, _rotulo_de_tempo(duracao)))
    return marcas


# --- Renderização ---------------------------------------------------------------------------------

def nome_do_relatorio(stem: str, data: datetime) -> str:
    """AAAA-MM-DD_HHMM_nome.html."""
    return f"{data:%Y-%m-%d_%H%M}_{stem}.html"


@lru_cache(maxsize=1)
def _ambiente() -> Environment:
    return Environment(loader=FileSystemLoader(config.TEMPLATES), autoescape=True,
                       undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


@lru_cache(maxsize=1)
def _fonte_base64() -> str:
    return base64.b64encode(config.FONTE_RELATORIO.read_bytes()).decode("ascii")


def _classe(cor: int) -> str:
    return "fn" if cor < 0 else f"f{cor}"


def _quando(data: datetime) -> str:
    return f"{data:%d/%m/%Y}, às {data:%H:%M}"


def _minutos_e_pct(falante: Falante) -> str:
    minutos = round(falante.segundos / 60)
    return f"{minutos} min, {falante.pct}%" if minutos else f"<1 min, {falante.pct}%"


def _arquivo(arquivo_origem: str | None) -> dict | None:
    """Nome e extensão separados: o nome é cortado com "…" na lateral, a extensão fica visível."""
    if not arquivo_origem:
        return None
    caminho = Path(arquivo_origem)
    return {"completo": arquivo_origem, "nome": caminho.stem, "ext": caminho.suffix}


def renderizar(notas: Notas, falas: list[Fala], *, data_reuniao: datetime, duracao: float | None,
               arquivo_origem: str | None, gerado_em: datetime, audio_src: str | None = None) -> str:
    """HTML completo do relatório (Opção B). `audio_src`: endereço relativo do áudio para o player."""
    falantes, segmentos, duracao_efetiva = montar_falantes(falas, duracao, notas.nomes)
    longa = duracao_efetiva >= 3600
    cores = {f.rotulo: f.cor for f in falantes}

    if duracao is not None:
        duracao_texto = _rotulo_de_tempo(duracao)
    elif falas:
        duracao_texto = "~" + _rotulo_de_tempo(duracao_efetiva)
    else:
        duracao_texto = "não disponível"

    def momento(segundos: int | None) -> dict | None:
        if segundos is None:
            return None
        return {"texto": formatar_momento(segundos, longa), "ancora": f"t-{segundos}"}

    tarefas = []
    for i, t in enumerate(notas.tarefas, 1):
        if t.rotulo_responsavel in cores:
            classe = _classe(cores[t.rotulo_responsavel])
        else:
            classe = "neutra"
        tarefas.append({
            "id": f"tarefa-{i}", "descricao": t.descricao,
            "responsavel": t.responsavel or "Não identificado", "identificado": bool(t.responsavel),
            "classe": classe, "prazo": t.prazo or "Sem prazo", "sem_prazo": not t.prazo,
            "momento": momento(t.momento),
        })

    vistos: set[int] = set()
    linhas = []
    for fala in falas:
        ancora = None if fala.inicio in vistos else f"t-{fala.inicio}"  # id único por segundo
        vistos.add(fala.inicio)
        linhas.append({"ancora": ancora, "inicio": fala.inicio, "hora": formatar_momento(fala.inicio, longa),
                       "falante": notas.nomes.get(fala.rotulo, fala.rotulo),
                       "classe": _classe(cores.get(fala.rotulo, -1)), "texto": fala.texto})

    marcas = marcas_de_tempo(duracao_efetiva) if falas else []
    falas_texto = f"{len(falas)} fala" if len(falas) == 1 else f"{len(falas)} falas"
    contexto = {
        "titulo": notas.titulo,
        "data_curta": f"{data_reuniao:%d/%m/%Y}",
        "cabecalho_data": (f"Reunião de {data_reuniao.day} de {MESES[data_reuniao.month - 1]} de "
                           f"{data_reuniao.year}, às {data_reuniao:%H:%M}"),
        "gerado_em": _quando(gerado_em),
        "fonte": _fonte_base64(),
        "longa": longa,
        "modelo": config.MODELO,
        "duracao_texto": duracao_texto,
        "qtd_falantes": len(falantes),
        "qtd_falas": len(falas),
        "falas_texto": falas_texto,
        "arquivo": _arquivo(arquivo_origem),
        "indice": [
            {"id": "sec-resumo", "nome": "Resumo executivo", "qtd": ""},
            {"id": "sec-tarefas", "nome": "Tarefas", "qtd": len(notas.tarefas)},
            {"id": "sec-tecnicos", "nome": "Pontos técnicos", "qtd": len(notas.pontos_tecnicos)},
            {"id": "sec-decisoes", "nome": "Decisões tomadas", "qtd": len(notas.decisoes)},
            {"id": "sec-duvidas", "nome": "Dúvidas em aberto", "qtd": len(notas.duvidas)},
            {"id": "transcricao", "nome": "Transcrição", "qtd": falas_texto},
        ],
        "segmentos": [{"classe": _classe(s.cor), "left": f"{s.inicio_pct:.4f}", "width": f"{s.largura_pct:.4f}",
                       "titulo": s.titulo} for s in segmentos],
        "marcas": [{"left": f"{pos:.4f}", "rotulo": rotulo, "final": i == len(marcas) - 1 and i > 0,
                    "perto": i < len(marcas) - 1 and 100 - pos < 15}
                   for i, (pos, rotulo) in enumerate(marcas)],
        "falantes": [{"classe": _classe(f.cor), "nome": f.nome or f.rotulo, "rotulo": f.rotulo if f.nome else None,
                      "tempo": _minutos_e_pct(f)} for f in falantes],
        "rotulo_linha": "Linha do tempo das falas. " + "; ".join(
            f"{f.nome or f.rotulo}, {f.pct}%" for f in falantes),
        "resumo": notas.resumo,
        "tarefas": tarefas,
        "pontos": [{"tema": p.tema, "detalhe": p.detalhe, "momento": momento(p.momento)}
                   for p in notas.pontos_tecnicos],
        "listas": [
            {"id": "sec-decisoes", "titulo": "Decisões tomadas", "marcador": "decidido",
             "itens": [{"texto": d.texto, "momento": momento(d.momento)} for d in notas.decisoes]},
            {"id": "sec-duvidas", "titulo": "Dúvidas em aberto", "marcador": "em-aberto",
             "itens": [{"texto": d.texto, "momento": momento(d.momento)} for d in notas.duvidas]},
        ],
        "linhas": linhas,
        "audio_src": audio_src,
    }
    return _ambiente().get_template("relatorio.html.j2").render(**contexto)


def _caminho_do_audio(arquivo_origem: str | None, relatorio: Path) -> str | None:
    """Endereço relativo do relatório até o áudio em Processados (o HTML só aponta, não embute)."""
    if not arquivo_origem:
        return None
    relativo = os.path.relpath(config.PROCESSADOS / arquivo_origem, Path(relatorio).parent)
    return quote(relativo.replace(os.sep, "/"), safe="/")


def gerar_html(dados_json: Path, destino: Path | None = None) -> Path:
    """Lê Brutas/<nome>.json e o .txt de mesmo nome e grava o relatório. Retorna o caminho do .html."""
    dados_json = Path(dados_json)
    envelope = json.loads(dados_json.read_text(encoding="utf-8"))
    falas = ler_falas(dados_json.with_suffix(".txt").read_text(encoding="utf-8"))
    data = datetime.fromisoformat(envelope["data_reuniao"])
    duracao = envelope.get("duracao")
    notas = normalizar_notas(envelope["notas"], falas, data, duracao)
    if destino is None:
        config.criar_pastas()
        destino = config.NOTAS / nome_do_relatorio(dados_json.stem, data)
    origem = envelope.get("arquivo_origem")
    html = renderizar(notas, falas, data_reuniao=data, duracao=duracao, arquivo_origem=origem,
                      gerado_em=datetime.now(), audio_src=_caminho_do_audio(origem, destino))
    temporario = destino.with_suffix(".html.tmp")
    temporario.write_text(html, encoding="utf-8")
    temporario.replace(destino)  # grava inteiro ou nada
    return destino


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: venv/bin/python relatorio.py Brutas/<nome>.json")
    entrada = Path(sys.argv[1]).expanduser()
    if not entrada.is_file():
        sys.exit(f"Arquivo não encontrado: {entrada}")
    try:
        print(gerar_html(entrada))
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"Não foi possível gerar o relatório de {entrada.name}: {e}")
