from falas import Fala, ler_falas, para_segundos


def test_ler_falas_basico():
    falas = ler_falas("[00:00:05] Falante 1: Oi, tudo bem?\n[00:01:02] Falante 2: Tudo: e você?\n")
    assert falas == [Fala(5, "Falante 1", "Oi, tudo bem?"), Fala(62, "Falante 2", "Tudo: e você?")]


def test_ler_falas_ignora_lixo_e_aceita_falante_desconhecido():
    assert ler_falas("lixo\n\n[00:00:01] Falante ?: ruído\n") == [Fala(1, "Falante ?", "ruído")]


def test_para_segundos_aceita_formatos():
    assert para_segundos("01:02:03") == 3723
    assert para_segundos("12:45") == 765
    assert para_segundos("00:12:45.300") == 765
    assert para_segundos("ontem") is None
    assert para_segundos(None) is None
