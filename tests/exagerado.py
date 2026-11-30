"""Reunião com dados exagerados, para testar o layout do relatório nos limites.

600 falas de 8 falantes + "Falante ?", nome de 60 caracteres, título de 200, tarefas de 400
caracteres, uma palavra de 120 caracteres sem espaço, detalhe técnico de 1.500 e dúvidas vazias.

Gerar o HTML para olhar:  venv/bin/python -m tests.exagerado /caminho/relatorio-exagerado.html
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

FRASE = ("Revisar o fluxo de pagamento com o time de produto, conferir os limites de cada bandeira, "
         "atualizar a documentação interna e alinhar o cronograma com o financeiro antes da virada. ")
NOME_LONGO = "Maria Aparecida dos Santos Albuquerque de Oliveira Figueiredo"  # 60 caracteres
PALAVRA_SEM_ESPACO = "configuracao_do_gateway_de_pagamentos_" * 3 + "x" * 6  # 120 caracteres
ROTULOS = [f"Falante {n}" for n in range(1, 9)] + ["Falante ?"]


def _texto(tamanho: int) -> str:
    return (FRASE * (tamanho // len(FRASE) + 1))[:tamanho].rstrip(" ,") + "."


def _hora(segundos: int) -> str:
    return f"{segundos // 3600:02d}:{segundos % 3600 // 60:02d}:{segundos % 60:02d}"


def dados_exagerados() -> tuple[str, dict]:
    """(texto da transcrição, dados no formato do ESQUEMA)."""
    linhas = [f"[{_hora(i * 3)}] {ROTULOS[i % len(ROTULOS)]}: {_texto(40 + (i * 37) % 260)}" for i in range(600)]
    responsaveis = [NOME_LONGO, "Falante 2", "Falante 3", None, "time de infraestrutura", "Falante ?", "Falante 8"]
    tarefas = []
    for i in range(25):
        if i == 3:
            descricao = f"Trocar a variável {PALAVRA_SEM_ESPACO} no ambiente de homologação"
        elif i % 4 == 0:
            descricao = _texto(400)
        else:
            descricao = f"Tarefa {i + 1}: " + _texto(60 + i * 7)
        tarefas.append({
            "descricao": descricao,
            "responsavel": responsaveis[i % len(responsaveis)],
            "prazo": None if i % 3 == 0 else "sex., 20/11",
            "momento": _hora(i * 69) if i % 5 else None,
        })
    pontos = [{"tema": f"Tema técnico número {i + 1}" + (" com um nome bem comprido" if i == 2 else ""),
               "detalhe": _texto(1500 if i == 0 else 120 + i * 30),
               "momento": _hora(i * 141)} for i in range(12)]
    bruto = {
        "titulo": _texto(200),
        "participantes": [{"rotulo": "Falante 1", "nome": NOME_LONGO}]
                         + [{"rotulo": r, "nome": None} for r in ROTULOS[1:]],
        "resumo": " ".join([_texto(180)] * 3),
        "tarefas": tarefas,
        "pontos_tecnicos": pontos,
        "decisoes": [{"texto": _texto(90 + i * 40), "momento": _hora(i * 300)} for i in range(6)],
        "duvidas": [],
    }
    return "\n".join(linhas) + "\n", bruto


if __name__ == "__main__":
    from falas import ler_falas
    from notas import normalizar_notas
    from relatorio import renderizar

    if len(sys.argv) != 2:
        sys.exit("Uso: venv/bin/python -m tests.exagerado <destino.html>")
    data = datetime(2026, 11, 18, 16, 23)
    txt, bruto = dados_exagerados()
    falas = ler_falas(txt)
    notas = normalizar_notas(bruto, falas, data, 1800.0)
    html = renderizar(notas, falas, data_reuniao=data, duracao=1800.0,
                      arquivo_origem="gravacao-" + "x" * 150 + ".mp3", gerado_em=data)
    destino = Path(sys.argv[1])
    destino.write_text(html, encoding="utf-8")
    print(destino)
