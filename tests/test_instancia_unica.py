import os

from instancia_unica import InstanciaUnica


def test_primeira_instancia_toma_a_trava(tmp_path):
    primeira = InstanciaUnica(tmp_path)
    assert primeira.tomar()
    primeira.soltar()


def test_segunda_instancia_nao_toma_e_informa_o_pid(tmp_path):
    primeira = InstanciaUnica(tmp_path)
    segunda = InstanciaUnica(tmp_path)
    assert primeira.tomar()
    assert not segunda.tomar()
    assert segunda.pid_de_quem_segura() == str(os.getpid())
    primeira.soltar()


def test_trava_solta_pode_ser_tomada_de_novo(tmp_path):
    primeira = InstanciaUnica(tmp_path)
    assert primeira.tomar()
    primeira.soltar()
    seguinte = InstanciaUnica(tmp_path)
    assert seguinte.tomar()
    seguinte.soltar()


def test_pid_desconhecido_sem_registro(tmp_path):
    assert InstanciaUnica(tmp_path).pid_de_quem_segura() == "?"
