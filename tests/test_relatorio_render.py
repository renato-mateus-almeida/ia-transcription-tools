import json
import re
from datetime import datetime

import pytest

import config
from conftest import TXT_EXEMPLO
from falas import Fala, ler_falas
from notas import normalizar_notas
from relatorio import gerar_html, nome_do_relatorio, renderizar

DATA = datetime(2026, 11, 18, 16, 23)
FALAS = ler_falas(TXT_EXEMPLO)
META = dict(data_reuniao=DATA, duracao=200.0, arquivo_origem="reuniao.mp3", gerado_em=DATA)


@pytest.fixture
def notas_exemplo(bruto_valido):
    return normalizar_notas(bruto_valido, FALAS, DATA, 200.0)


@pytest.fixture
def notas_vazias(bruto_valido):
    for secao in ("tarefas", "pontos_tecnicos", "decisoes", "duvidas"):
        bruto_valido[secao] = []
    return normalizar_notas(bruto_valido, FALAS, DATA, 200.0)


def test_escapa_html_e_chaves(notas_exemplo):
    falas = [Fala(0, "Falante 1", "<script>alert(1)</script>")]
    notas_exemplo.resumo = "<b>x</b> {{ 7*7 }}"
    html = renderizar(notas_exemplo, falas, **META)
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html
    assert "&lt;b&gt;x&lt;/b&gt; {{ 7*7 }}" in html


def test_sem_referencias_externas(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)
    assert "default-src 'none'" in html and "@import" not in html
    assert not re.search(r'(?:src|href)\s*=\s*"(?:https?:)?//', html)
    assert not re.search(r"url\((?!data:)", html)


def test_nenhum_dado_dentro_do_script(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)
    scripts = " ".join(re.findall(r"<script>(.*?)</script>", html, re.DOTALL))
    assert scripts and "deploy" not in scripts and "Ana" not in scripts


def test_secoes_vazias(notas_vazias):
    assert renderizar(notas_vazias, FALAS, **META).count("Nenhum item identificado.") == 4


def test_texto_longo_nunca_e_cortado(notas_exemplo):
    notas_exemplo.pontos_tecnicos[0].detalhe = "palavra " * 400
    assert ("palavra " * 400).strip() in renderizar(notas_exemplo, FALAS, **META)


def test_links_de_horario(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)  # a tarefa de bruto_valido tem momento 95
    assert 'href="#t-95"' in html and 'id="t-95"' in html


def test_ancoras_de_fala_unicas(notas_exemplo):
    falas = [Fala(10, "Falante 1", "a"), Fala(10, "Falante 2", "b"), Fala(20, "Falante 1", "c")]
    html = renderizar(notas_exemplo, falas, **META)
    assert html.count('id="t-10"') == 1 and html.count('id="t-20"') == 1


def test_responsavel_nao_identificado_e_sem_prazo(notas_exemplo):
    notas_exemplo.tarefas[0].responsavel = notas_exemplo.tarefas[0].rotulo_responsavel = None
    notas_exemplo.tarefas[0].prazo = None
    html = renderizar(notas_exemplo, FALAS, **META)
    assert "Não identificado" in html and "Sem prazo" in html


def test_duracao_aproximada_sem_audio(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **{**META, "duracao": None})
    assert "~3 min" in html  # última fala em 02:15 + média das anteriores (67 s) ≈ 3 min


def test_cabecalho_com_data_por_extenso(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)
    assert "Reunião de 18 de novembro de 2026, às 16:23" in html
    assert "Ana (Falante 1)" in html or "Ana" in html


def test_rolagem_suave_so_sem_pedido_de_movimento_reduzido(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)
    assert "@media (prefers-reduced-motion: no-preference){html{scroll-behavior:smooth}}" in html


def test_uma_fala_no_singular(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS[:1], **META)
    assert "1 falas" not in html
    assert '<span class="qtd">1 fala</span>' in html and "1 fala, " in html


def test_sem_falas_nao_quebra(notas_vazias):
    html = renderizar(notas_vazias, [], data_reuniao=DATA, duracao=None, arquivo_origem=None, gerado_em=DATA)
    assert "Transcrição completa" in html


def test_gerar_html_sobrescreve_e_usa_duracao_do_json(pastas, bruto_valido):
    (config.BRUTAS / "reuniao.txt").write_text(TXT_EXEMPLO, encoding="utf-8")
    dados = config.BRUTAS / "reuniao.json"
    dados.write_text(json.dumps({"versao": 1, "data_reuniao": "2026-11-18T16:23:00", "duracao": 2280.0,
                                 "arquivo_origem": "reuniao.mp3", "notas": bruto_valido}), encoding="utf-8")
    primeiro, segundo = gerar_html(dados), gerar_html(dados)
    assert primeiro == segundo == config.NOTAS / "2026-11-18_1623_reuniao.html"
    assert len(list(config.NOTAS.iterdir())) == 1
    assert "38 min" in segundo.read_text(encoding="utf-8")


def test_nome_do_relatorio():
    assert nome_do_relatorio("reuniao", DATA) == "2026-11-18_1623_reuniao.html"


def _envelope(pastas, bruto, arquivo_origem):
    (config.BRUTAS / "reuniao.txt").write_text(TXT_EXEMPLO, encoding="utf-8")
    dados = config.BRUTAS / "reuniao.json"
    dados.write_text(json.dumps({"versao": 1, "data_reuniao": "2026-11-18T16:23:00", "duracao": 200.0,
                                 "arquivo_origem": arquivo_origem, "notas": bruto}), encoding="utf-8")
    return dados


def test_player_aponta_para_o_audio_em_processados(pastas, bruto_valido):
    html = gerar_html(_envelope(pastas, bruto_valido, "reunião de equipe.mp3")).read_text(encoding="utf-8")
    assert '<audio id="player" controls preload="metadata" src="../Processados/reuni%C3%A3o%20de%20equipe.mp3">' in html
    assert "Áudio não encontrado em Processados" in html


def test_sem_audio_nao_tem_player(pastas, bruto_valido):
    assert "<audio" not in gerar_html(_envelope(pastas, bruto_valido, None)).read_text(encoding="utf-8")


def test_bloqueio_libera_so_midia_local(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)
    politica = re.search(r'Content-Security-Policy" content="([^"]+)"', html).group(1)
    assert "default-src 'none'" in politica
    midia = re.search(r"media-src ([^;]+)", politica).group(1)
    assert "http" not in midia and "*" not in midia


def test_falas_tem_inicio_e_horario_clicavel(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)
    assert 'data-inicio="95"' in html and '<a class="hora" href="#t-95">01:35</a>' in html


def test_atributo_hidden_vence_o_css_do_player(notas_exemplo):
    # o JS esconde o player com "hidden" quando o áudio falta; o display:block do CSS não pode vencer
    assert "[hidden]{display:none !important}" in renderizar(notas_exemplo, FALAS, **META)
