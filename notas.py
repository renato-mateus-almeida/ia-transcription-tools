"""Esquema dos dados que o Claude devolve e a validação/normalização contra as falas.

O Claude responde no formato de ESQUEMA (via `claude -p --json-schema`). Antes de virar relatório,
os dados passam por `normalizar_notas`, que confere tipos, ajusta horários para falas que existem,
liga responsáveis aos participantes e descarta itens vazios. Nada é inventado aqui.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime

from falas import Fala, para_segundos

_TEXTO_OU_NULO = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_MOMENTO = {
    **_TEXTO_OU_NULO,
    "description": "Horário hh:mm:ss da linha da transcrição onde o assunto aparece; null se não houver.",
}


def _objeto(propriedades: dict, descricao: str) -> dict:
    return {"type": "object", "description": descricao, "properties": propriedades,
            "required": list(propriedades), "additionalProperties": False}


def _lista(item: dict, descricao: str) -> dict:
    return {"type": "array", "description": descricao, "items": item}


# Os limites de tamanho ficam só nas descrições: orientam o Claude, mas o layout aguenta se passar.
ESQUEMA: dict = _objeto(
    {
        "titulo": {"type": "string", "description": "Assunto da reunião em uma frase, até ~90 caracteres."},
        "participantes": _lista(
            _objeto(
                {
                    "rotulo": {"type": "string", "description": 'Rótulo da transcrição, ex.: "Falante 1".'},
                    "nome": {**_TEXTO_OU_NULO,
                             "description": "Nome, só se alguém chamou esse falante pelo nome; senão null."},
                },
                "Um falante que aparece na transcrição.",
            ),
            "Todos os rótulos de falante que aparecem na transcrição.",
        ),
        "resumo": {"type": "string", "description": "Resumo executivo em 3 a 6 frases."},
        "tarefas": _lista(
            _objeto(
                {
                    "descricao": {"type": "string", "description": "O que precisa ser feito."},
                    "responsavel": {**_TEXTO_OU_NULO,
                                    "description": "Nome ou rótulo do falante, ou quem foi citado; null se ninguém."},
                    "prazo": {**_TEXTO_OU_NULO,
                              "description": 'Prazo convertido com a data da reunião (ex.: "sex., 20/11"); null se não houver.'},
                    "momento": _MOMENTO,
                },
                "Uma tarefa.",
            ),
            "Tarefas em ordem de importância; lista vazia se não houver.",
        ),
        "pontos_tecnicos": _lista(
            _objeto(
                {
                    "tema": {"type": "string", "description": "Tema curto, até ~40 caracteres."},
                    "detalhe": {"type": "string", "description": "Detalhe técnico completo."},
                    "momento": _MOMENTO,
                },
                "Um ponto técnico.",
            ),
            "Pontos técnicos em ordem de importância; lista vazia se não houver.",
        ),
        "decisoes": _lista(
            _objeto({"texto": {"type": "string"}, "momento": _MOMENTO}, "Uma decisão tomada."),
            "Decisões na ordem em que aconteceram; lista vazia se não houver.",
        ),
        "duvidas": _lista(
            _objeto({"texto": {"type": "string"}, "momento": _MOMENTO}, "Uma dúvida em aberto."),
            "Dúvidas em aberto na ordem em que surgiram; lista vazia se não houver.",
        ),
    },
    "Dados de uma reunião extraídos da transcrição.",
)


@dataclass
class Item:
    texto: str
    momento: int | None


@dataclass
class Tarefa:
    descricao: str
    responsavel: str | None
    rotulo_responsavel: str | None  # rótulo do falante, quando o responsável é um participante
    prazo: str | None
    momento: int | None


@dataclass
class PontoTecnico:
    tema: str
    detalhe: str
    momento: int | None


@dataclass
class Notas:
    titulo: str
    nomes: dict[str, str]  # rótulo → nome, só para falantes que existem e foram identificados
    resumo: str
    tarefas: list[Tarefa]
    pontos_tecnicos: list[PontoTecnico]
    decisoes: list[Item]
    duvidas: list[Item]


def ajustar_momento(momento: str | None, falas: list[Fala], duracao: float | None) -> int | None:
    """Início da fala com aquele horário (ou da anterior mais próxima); None se não der para apontar."""
    segundos = para_segundos(momento)
    if segundos is None or not falas or (duracao is not None and segundos > duracao):
        return None
    inicios = [f.inicio for f in falas]
    i = bisect_right(inicios, segundos) - 1
    return inicios[max(i, 0)]


# --- Leitura com conferência de tipos (ValueError = resposta fora do formato) -----------------------

def _campo(dados: dict, chave: str, tipo: type, onde: str):
    if not isinstance(dados, dict) or chave not in dados:
        raise ValueError(f"campo ausente: {onde}{chave}")
    valor = dados[chave]
    if not isinstance(valor, tipo):
        raise ValueError(f"tipo inválido em {onde}{chave}: {type(valor).__name__}")
    return valor


def _texto(dados: dict, chave: str, onde: str = "") -> str:
    return _campo(dados, chave, str, onde).strip()


def _opcional(dados: dict, chave: str, onde: str = "") -> str | None:
    valor = _campo(dados, chave, (str, type(None)), onde)
    return (valor.strip() or None) if valor is not None else None


def _itens(dados: dict, chave: str) -> list[dict]:
    lista = _campo(dados, chave, list, "")
    for i, item in enumerate(lista):
        if not isinstance(item, dict):
            raise ValueError(f"item inválido em {chave}[{i}]")
    return lista


_NOME_E_ROTULO = re.compile(r"^(.*?)\s*\((Falante [^)]+)\)$")  # "Ana (Falante 1)"


def normalizar_notas(bruto: dict, falas: list[Fala], data_reuniao: datetime,
                     duracao: float | None = None) -> Notas:
    """Confere e limpa os dados do Claude. Levanta ValueError se faltar campo ou o tipo estiver errado."""
    if not isinstance(bruto, dict):
        raise ValueError("a resposta não é um objeto JSON")

    def momento(item: dict, onde: str) -> int | None:
        return ajustar_momento(_opcional(item, "momento", onde), falas, duracao)

    rotulos = {f.rotulo for f in falas}
    nomes: dict[str, str] = {}
    for i, p in enumerate(_itens(bruto, "participantes")):
        rotulo, nome = _texto(p, "rotulo", f"participantes[{i}]."), _opcional(p, "nome", f"participantes[{i}].")
        if rotulo in rotulos and nome:
            nomes[rotulo] = nome

    # Responsável → rótulo, comparando sem diferenciar maiúsculas com rótulos e nomes conhecidos.
    por_texto = {r.casefold(): r for r in rotulos} | {n.casefold(): r for r, n in nomes.items()}

    def ligar(responsavel: str | None) -> tuple[str | None, str | None]:
        if responsavel is None:
            return None, None
        m = _NOME_E_ROTULO.match(responsavel)
        chaves = [responsavel] + ([m.group(2), m.group(1)] if m else [])
        for chave in chaves:
            rotulo = por_texto.get(chave.casefold())
            if rotulo:
                return nomes.get(rotulo, rotulo), rotulo
        return responsavel, None

    tarefas = []
    for i, t in enumerate(_itens(bruto, "tarefas")):
        onde = f"tarefas[{i}]."
        descricao = _texto(t, "descricao", onde)
        responsavel, rotulo = ligar(_opcional(t, "responsavel", onde))
        prazo, quando = _opcional(t, "prazo", onde), momento(t, onde)
        if descricao:
            tarefas.append(Tarefa(descricao, responsavel, rotulo, prazo, quando))

    pontos = []
    for i, p in enumerate(_itens(bruto, "pontos_tecnicos")):
        onde = f"pontos_tecnicos[{i}]."
        tema, detalhe, quando = _texto(p, "tema", onde), _texto(p, "detalhe", onde), momento(p, onde)
        if tema or detalhe:
            pontos.append(PontoTecnico(tema, detalhe, quando))

    def simples(chave: str) -> list[Item]:
        itens = []
        for i, d in enumerate(_itens(bruto, chave)):
            onde = f"{chave}[{i}]."
            texto, quando = _texto(d, "texto", onde), momento(d, onde)
            if texto:
                itens.append(Item(texto, quando))
        return itens

    decisoes, duvidas = simples("decisoes"), simples("duvidas")
    titulo = _texto(bruto, "titulo") or f"Reunião de {data_reuniao:%d/%m/%Y}"
    resumo = _texto(bruto, "resumo")
    return Notas(titulo, nomes, resumo, tarefas, pontos, decisoes, duvidas)
