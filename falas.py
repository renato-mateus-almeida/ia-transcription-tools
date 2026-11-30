"""Leitura das falas da transcrição bruta (`[hh:mm:ss] Falante N: texto`) e de horários."""

from __future__ import annotations

import re
from dataclasses import dataclass

# O rótulo vai até o primeiro ": " (o texto da fala pode conter ":").
_LINHA = re.compile(r"^\[(\d{2}):(\d{2}):(\d{2})\] (.+?): (.*)$")
# hh:mm:ss ou mm:ss, com fração opcional (o Claude às vezes devolve "12:45" ou "00:12:45.300").
_HORARIO = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[.,]\d+)?$")


@dataclass(frozen=True)
class Fala:
    inicio: int  # segundos desde o começo da gravação
    rotulo: str  # "Falante 1", "Falante ?"...
    texto: str


def ler_falas(texto: str) -> list[Fala]:
    """Falas na ordem do arquivo; linhas fora do formato são ignoradas."""
    falas = []
    for linha in texto.splitlines():
        m = _LINHA.match(linha.strip())
        if m:
            h, mi, s, rotulo, fala = m.groups()
            falas.append(Fala(int(h) * 3600 + int(mi) * 60 + int(s), rotulo, fala.strip()))
    return falas


def para_segundos(hora: str | None) -> int | None:
    """'01:02:03' → 3723; '12:45' → 765; formato inválido ou None → None."""
    if not isinstance(hora, str):
        return None
    m = _HORARIO.match(hora.strip())
    if not m:
        return None
    h, mi, s = m.groups()
    return int(h or 0) * 3600 + int(mi) * 60 + int(s)
