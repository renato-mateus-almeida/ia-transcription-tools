import numpy as np

from gravacao.mistura import GANHO_MAXIMO, VOLUME_ALVO, AudioDoSistema, NivelamentoDoSistema, misturar, para_mono


def amostras_int16(*valores: int) -> bytes:
    return np.array(valores, dtype=np.int16).tobytes()


def test_para_mono_tira_a_media_dos_canais():
    assert para_mono(amostras_int16(100, 300, -50, 50), canais=2).tolist() == [200.0, 0.0]


def test_misturar_soma_e_limita_ao_maior_volume_possivel():
    microfone = np.array([1000.0, 30000.0, -30000.0])
    sistema = np.array([500.0, 10000.0, -10000.0])
    assert np.frombuffer(misturar(microfone, sistema), dtype=np.int16).tolist() == [1500, 32767, -32768]


def test_sistema_em_silencio_vira_bloco_de_zeros():
    sistema = AudioDoSistema(taxa_do_sistema=48000, taxa_do_microfone=48000)
    assert sistema.retirar(4).tolist() == [0.0, 0.0, 0.0, 0.0]


def test_sistema_entrega_na_ordem_e_completa_com_silencio():
    sistema = AudioDoSistema(taxa_do_sistema=48000, taxa_do_microfone=48000)
    sistema.guardar(np.array([1.0, 2.0, 3.0]))
    assert sistema.retirar(2).tolist() == [1.0, 2.0]
    assert sistema.retirar(2).tolist() == [3.0, 0.0]


def test_sistema_descarta_o_excesso_acumulado_para_nao_atrasar():
    sistema = AudioDoSistema(taxa_do_sistema=10, taxa_do_microfone=10)  # guarda no máximo 0,5 s = 5 amostras
    sistema.guardar(np.arange(1.0, 9.0))
    assert sistema.retirar(5).tolist() == [4.0, 5.0, 6.0, 7.0, 8.0]


def test_nivelamento_aumenta_o_sistema_baixo_ate_o_ganho_maximo():
    baixo = np.full(10, 100.0)  # volume do Windows baixo: o loopback chega ~30 dB abaixo
    assert np.allclose(NivelamentoDoSistema().nivelar(baixo), 100.0 * GANHO_MAXIMO)


def test_nivelamento_leva_o_pico_ao_volume_alvo_sem_estourar():
    medio = np.array([0.0, 2000.0, -4000.0])
    assert np.isclose(np.abs(NivelamentoDoSistema().nivelar(medio)).max(), VOLUME_ALVO)
    alto = np.array([0.0, 32000.0])
    assert np.isclose(np.abs(NivelamentoDoSistema().nivelar(alto)).max(), VOLUME_ALVO)


def test_nivelamento_mantem_o_silencio():
    assert NivelamentoDoSistema().nivelar(np.zeros(5)).tolist() == [0.0] * 5


def test_nivelamento_nao_aumenta_de_repente_depois_de_um_trecho_alto():
    nivelamento = NivelamentoDoSistema()
    nivelamento.nivelar(np.array([16000.0]))
    depois = nivelamento.nivelar(np.array([1000.0]))  # o pico recente ainda segura o ganho
    assert np.abs(depois).max() < 1100.0


def test_sistema_com_outra_taxa_e_ajustado_ao_ritmo_do_microfone():
    sistema = AudioDoSistema(taxa_do_sistema=44100, taxa_do_microfone=48000)
    sistema.guardar(np.ones(4410))
    bloco = sistema.retirar(4800)
    assert len(bloco) == 4800 and np.allclose(bloco, 1.0)
