import subprocess
from pathlib import Path

import pytest

import relatorio
from falas import Fala
from relatorio import duracao_do_audio, formatar_momento, marcas_de_tempo, montar_falantes, porcentagens


def test_porcentagens_somam_100():
    assert porcentagens([1155, 540, 230, 250, 105]) == [51, 24, 10, 11, 4]
    assert porcentagens([]) == [] and porcentagens([0, 0]) == [0, 0]


def test_montar_falantes_com_centenas_de_falas():
    falas = [Fala(i * 3, f"Falante {i % 9 + 1}", "x") for i in range(600)]
    falantes, segmentos, dur = montar_falantes(falas, 1800.0, {})
    assert len(segmentos) == 600 and dur == 1800.0
    assert sum(s.largura_pct for s in segmentos) == pytest.approx(100.0)
    assert all(s.largura_pct >= 0 and s.inicio_pct + s.largura_pct <= 100.0001 for s in segmentos)
    assert {f.cor for f in falantes} == set(range(8))  # o 9º falante reaproveita a cor 0


def test_montar_falantes_tempos_nomes_e_falante_desconhecido():
    falas = [Fala(0, "Falante 2", "a"), Fala(60, "Falante ?", "b"), Fala(90, "Falante 1", "c")]
    falantes, segmentos, dur = montar_falantes(falas, 120.0, {"Falante 1": "Ana"})
    assert [(f.rotulo, f.nome, f.cor, f.segundos, f.pct) for f in falantes] == [
        ("Falante 2", None, 0, 60.0, 50), ("Falante ?", None, -1, 30.0, 25), ("Falante 1", "Ana", 1, 30.0, 25)]
    assert segmentos[2].titulo == "Ana (Falante 1), de 01:30 a 02:00"


def test_montar_falantes_sem_duracao_usa_media_das_falas():
    falas = [Fala(0, "Falante 1", "a"), Fala(10, "Falante 2", "b"), Fala(30, "Falante 1", "c")]
    falantes, _, dur = montar_falantes(falas, None, {})
    assert dur == 45.0  # última fala recebe a média das anteriores (15 s)
    assert [f.segundos for f in falantes] == [25.0, 20.0]


def test_montar_falantes_duracao_antes_da_ultima_fala_cai_na_media():
    falas = [Fala(0, "Falante 1", "a"), Fala(10, "Falante 2", "b"), Fala(30, "Falante 1", "c")]
    _, segmentos, dur = montar_falantes(falas, 25.0, {})  # ffprobe arredondou para menos
    assert dur == 45.0 and all(s.largura_pct >= 0 for s in segmentos)


def test_montar_falantes_sem_falas_e_sem_duracao():
    assert montar_falantes([], None, {}) == ([], [], 0.0)


def test_marcas_de_tempo():
    assert [r for _, r in marcas_de_tempo(2280)] == ["0", "10 min", "20 min", "30 min", "38 min"]
    assert [r for _, r in marcas_de_tempo(7200)] == ["0", "30 min", "1 h", "1 h 30", "2 h"]
    assert [r for _, r in marcas_de_tempo(180)] == ["0", "3 min"]


def test_marcas_de_tempo_posicoes_e_marca_colada_na_final():
    marcas = marcas_de_tempo(2280)
    assert marcas[0] == (0.0, "0") and marcas[-1] == (100.0, "38 min")
    assert marcas[1][0] == pytest.approx(600 / 2280 * 100)
    # 41 min: a marca de 40 min fica a menos de 8% da final e sai
    assert [r for _, r in marcas_de_tempo(41 * 60)] == ["0", "10 min", "20 min", "30 min", "41 min"]


def test_marcas_de_tempo_gravacao_curta():
    assert [r for _, r in marcas_de_tempo(39)] == ["0", "39 s"]


def test_formatar_momento():
    assert formatar_momento(765, False) == "12:45"
    assert formatar_momento(3723, True) == "1:02:03"
    assert formatar_momento(95, True) == "0:01:35"


def test_duracao_do_audio(monkeypatch):
    audio = Path("/x/reuniao.mp3")  # o separador depende do sistema: comparar com str(audio)

    def ok(comando, **kwargs):
        assert comando[0] == "ffprobe" and comando[-1] == str(audio)
        assert kwargs["encoding"] == "utf-8"
        return subprocess.CompletedProcess(comando, 0, stdout="2280.5\n", stderr="")

    monkeypatch.setattr(relatorio.subprocess, "run", ok)
    assert duracao_do_audio(audio) == 2280.5

    for erro in (subprocess.CalledProcessError(1, "ffprobe"), OSError("sem ffprobe")):
        def falha(comando, erro=erro, **kwargs):
            raise erro
        monkeypatch.setattr(relatorio.subprocess, "run", falha)
        assert duracao_do_audio(Path("/x/reuniao.mp3")) is None
