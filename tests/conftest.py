"""Dados e pastas de teste compartilhados (nada aqui usa GPU nem chama o Claude)."""

from __future__ import annotations

import pytest

import config

TXT_EXEMPLO = (
    "[00:00:00] Falante 1: Bom dia, vamos fechar o deploy.\n"
    "[00:01:35] Falante 2: Eu subo o deploy até sexta.\n"
    "[00:02:15] Falante 1: Fechado.\n"
)


@pytest.fixture
def bruto_valido() -> dict:
    """Dados no formato do ESQUEMA (notas.py), como o Claude devolveria para TXT_EXEMPLO."""
    return {
        "titulo": "Fechamento do deploy da semana",
        "participantes": [
            {"rotulo": "Falante 1", "nome": "Ana"},
            {"rotulo": "Falante 2", "nome": None},
        ],
        "resumo": "A equipe combinou de fechar o deploy nesta semana. O Falante 2 sobe o deploy até sexta.",
        "tarefas": [
            {"descricao": "Subir o deploy", "responsavel": "Falante 2", "prazo": "sex., 20/11",
             "momento": "00:01:35"},
        ],
        "pontos_tecnicos": [
            {"tema": "Deploy", "detalhe": "O deploy da semana sobe até sexta.", "momento": "00:01:35"},
        ],
        "decisoes": [
            {"texto": "Fechar o deploy nesta semana.", "momento": "00:02:15"},
        ],
        "duvidas": [],
    }


@pytest.fixture
def pastas(tmp_path, monkeypatch):
    """Aponta as pastas de trabalho do config para tmp_path e cria todas."""
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    for nome, pasta in (("ENTRADA", "Entrada"), ("BRUTAS", "Brutas"), ("NOTAS", "Notas"),
                        ("PROCESSADOS", "Processados"), ("LOGS", "logs")):
        caminho = tmp_path / pasta
        caminho.mkdir()
        monkeypatch.setattr(config, nome, caminho)
    return tmp_path
