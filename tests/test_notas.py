from datetime import datetime

import pytest

from falas import Fala
from notas import ESQUEMA, ajustar_momento, normalizar_notas

FALAS = [Fala(0, "Falante 1", "a"), Fala(95, "Falante 2", "b"), Fala(135, "Falante 1", "c")]
DATA = datetime(2026, 11, 18, 16, 23)


def test_ajustar_momento():
    assert ajustar_momento("00:01:35", FALAS, 200) == 95
    assert ajustar_momento("00:02:00", FALAS, 200) == 95
    assert ajustar_momento("02:00", FALAS, 200) == 95
    assert ajustar_momento("00:10:00", FALAS, 200) is None
    assert ajustar_momento("xx", FALAS, 200) is None
    assert ajustar_momento(None, FALAS, 200) is None
    assert ajustar_momento("00:00:10", [], None) is None


def test_ajustar_momento_antes_da_primeira_fala_vai_para_a_primeira():
    falas = [Fala(30, "Falante 1", "a"), Fala(60, "Falante 2", "b")]
    assert ajustar_momento("00:00:05", falas, None) == 30


def test_participantes_e_responsaveis(bruto_valido):
    bruto_valido["participantes"].append({"rotulo": "Falante 9", "nome": "Zé"})
    bruto_valido["tarefas"] += [
        {"descricao": "x", "responsavel": "ana", "prazo": None, "momento": None},
        {"descricao": "y", "responsavel": "time de infra", "prazo": None, "momento": None},
    ]
    n = normalizar_notas(bruto_valido, FALAS, DATA, 200)
    assert n.nomes == {"Falante 1": "Ana"}
    assert [(t.responsavel, t.rotulo_responsavel) for t in n.tarefas] == [
        ("Falante 2", "Falante 2"), ("Ana", "Falante 1"), ("time de infra", None)]


def test_responsavel_no_formato_nome_e_rotulo(bruto_valido):
    bruto_valido["tarefas"][0]["responsavel"] = "Ana (Falante 1)"
    t = normalizar_notas(bruto_valido, FALAS, DATA).tarefas[0]
    assert (t.responsavel, t.rotulo_responsavel) == ("Ana", "Falante 1")


def test_textos_vazios_sao_descartados_e_espacos_removidos(bruto_valido):
    bruto_valido["decisoes"] = [{"texto": "  Decidido.  ", "momento": None}, {"texto": "   ", "momento": None}]
    n = normalizar_notas(bruto_valido, FALAS, DATA)
    assert [d.texto for d in n.decisoes] == ["Decidido."]


def test_titulo_vazio_vira_padrao(bruto_valido):
    bruto_valido["titulo"] = "  "
    assert normalizar_notas(bruto_valido, FALAS, DATA).titulo == "Reunião de 18/11/2026"


def test_campo_faltando_levanta_valueerror(bruto_valido):
    del bruto_valido["resumo"]
    with pytest.raises(ValueError):
        normalizar_notas(bruto_valido, FALAS, DATA)


def test_tipo_errado_levanta_valueerror(bruto_valido):
    bruto_valido["tarefas"] = "não é lista"
    with pytest.raises(ValueError):
        normalizar_notas(bruto_valido, FALAS, DATA)


def test_esquema_exige_todas_as_secoes():
    assert set(ESQUEMA["required"]) == {"titulo", "participantes", "resumo", "tarefas",
                                        "pontos_tecnicos", "decisoes", "duvidas"}
