from datetime import datetime

from falas import ler_falas
from notas import normalizar_notas
from relatorio import renderizar
from tests.exagerado import dados_exagerados

DATA = datetime(2026, 11, 18, 16, 23)


def test_exagerado_renderiza_tudo():
    txt, bruto = dados_exagerados()
    falas = ler_falas(txt)
    notas = normalizar_notas(bruto, falas, DATA, 1800.0)
    html = renderizar(notas, falas, data_reuniao=DATA, duracao=1800.0,
                      arquivo_origem="gravacao-" + "x" * 150 + ".mp3", gerado_em=DATA)
    assert len(falas) == 600 and len(notas.tarefas) == 25
    for tarefa in bruto["tarefas"]:
        assert tarefa["descricao"] in html
    assert html.count('id="t-') == 600
    assert html.count("Nenhum item identificado.") == 1
