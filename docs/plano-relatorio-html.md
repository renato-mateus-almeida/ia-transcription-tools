# Relatório em HTML — Plano de implementação

> **Para quem executa:** use superpowers:executing-plans (ou superpowers:subagent-driven-development) para
> implementar tarefa a tarefa. Passos com caixa (`- [ ]`) para acompanhar.
> Leia antes o `CLAUDE.md` (armadilhas do projeto) e o documento da alteração.

**Objetivo:** trocar a nota em Markdown por um relatório HTML autocontido (Opção B), gerado a partir de
dados estruturados que o `claude -p` devolve.

**Arquitetura:** `analise.py` chama o `claude -p` com `--json-schema` e guarda os dados em
`Brutas/<nome>.json`. `notas.py` valida e normaliza esses dados contra as falas lidas por `falas.py`.
`relatorio.py` calcula duração, barra de falantes e marcas de tempo e renderiza
`templates/relatorio.html.j2` (Jinja2) num único arquivo HTML, com CSS, fonte e JS embutidos.

**Tecnologias:** Python 3.12, Jinja2 3.1.6 (já no `requirements.txt`), `ffprobe` (vem com o ffmpeg),
pytest (só para desenvolvimento), Chrome headless e navegador do app para checagem visual.

**Spec:** [`docs/alteracao-relatorio-html.md`](alteracao-relatorio-html.md) (aprovado em 18/11/2026).
Protótipo de referência: `docs/prototipo/relatorio-opcao-b.dc.html`.

| Tarefa do PRD | Tarefas deste plano |
|---|---|
| T13 — Dados estruturados do Claude | 1, 2, 3 |
| T14 — Template HTML e renderização | 4, 5, 6 |
| T15 — Integração no fluxo automático | 7 |
| T16 — Exemplo e documentação | 8 |

## Restrições globais

- **Fluxo do `CLAUDE.md`:**
  - uma tarefa do PRD por vez;
  - plano curto e aprovação antes de começar;
  - no fim, verificar o "Pronto quando" e mostrar como testar;
  - só avançar depois que o usuário confirmar;
  - marcar `✅` no PRD;
  - **sugerir** a mensagem de commit: commit e push só quando o usuário pedir, sem `Co-Authored-By`
    nem "Generated with Claude Code".
- **Trabalhar no branch `feat/relatorio-html`**, criado a partir de `main`.
- **O serviço `transcritor` continua rodando durante o desenvolvimento.** Até a Tarefa 7, nada pode
  quebrar o caminho atual `observador → gerar_nota → .md`. Por isso, o prompt novo nasce como
  `prompt_dados.md` e só vira `prompt.md` na Tarefa 7.
- **Nunca rodar `observador.py` à mão com o serviço ativo** (trava `flock`). Para testes de ponta a
  ponta: `systemctl --user restart transcritor`.
- **`claude -p`:** manter `--tools ""`, `--strict-mcp-config`, `--no-session-persistence`,
  `--output-format json`, `cwd=config.BASE_DIR`, `env=_ambiente_limpo()` e
  `timeout=config.CLAUDE_TIMEOUT`, e acrescentar `--json-schema <ESQUEMA em JSON>`. Os dados vêm em
  `structured_output`; se faltar, tenta-se `json.loads(result)`.
- **Dependências:** nenhuma nova de produção. `pytest` vai só em `requirements-dev.txt`. Jinja2 com
  `autoescape=True` e `undefined=StrictUndefined`.
- **Saída:** `Notas/AAAA-MM-DD_HHMM_<nome>.html`, com escrita atômica (`.tmp` + `replace`). As notas
  `.md` antigas não são tocadas, e a pasta continua `Notas`.
- **HTML autocontido:**
  - `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:">`;
  - nenhum `src`/`href` de recurso externo, `url()` que não seja `data:`, nem `@import`;
  - nenhum dado dentro do `<script>`.
- **Fonte:** Atkinson Hyperlegible Next (SIL OFL 1.1), subconjunto latino, peso variável, embutida
  como `data:font/woff2;base64`, com `OFL.txt` versionado. Fallback: `system-ui, sans-serif`.
- **Cores do tema claro:**

  | Uso | Cor |
  |---|---|
  | Fundo | `#FFFFFF` |
  | Texto | `#18212D` |
  | Texto secundário | `#556070` |
  | Texto de detalhe | `#2F3A47` |
  | Linhas | `#DDE1DA` e `#E6E9E3` |
  | Foco | `#2747A6` |
  | Falantes 0 a 7 | `#2747A6` `#CC7419` `#8E5BB8` `#2E8C7E` `#B0436A` `#6B7F22` `#8A5A2B` `#4F5D75` |
  | `Falante ?` | `#8A949F` |

- **Cores do tema escuro** (`prefers-color-scheme: dark`):

  | Uso | Cor |
  |---|---|
  | Fundo | `#12171E` |
  | Texto | `#E6E9EE` |
  | Texto secundário | `#A3ADB9` |
  | Texto de detalhe | `#C9D0D8` |
  | Linhas | `#2A323C` e `#232A33` |
  | Foco | `#8FB0FF` |
  | Falantes 0 a 7 | `#7F9CF0` `#F0A35A` `#C39BE6` `#5CC4B3` `#E683A6` `#A9BE5A` `#C99A6B` `#9DA9BF` |
  | `Falante ?` | `#6E7781` |

  A partir do 9º falante, as cores se repetem (índice `% 8`).
- **Layout (Opção B):**
  - coluna centralizada de até 1080 px;
  - coluna lateral (índice "Nesta reunião" e "Sobre a gravação") só ao lado de título, barra e
    resumo;
  - de Tarefas para baixo, largura total;
  - abaixo de 900 px, o índice vai para depois do resumo;
  - textos corridos com até ~70ch.
- **Conteúdo principal nunca é cortado nem escondido.** Só a transcrição completa fica num
  `<details>` fechado.
- **Horários:** `mm:ss` em gravações de menos de 1 h; `h:mm:ss` nas mais longas. Âncora de fala:
  `id="t-<segundos>"`.
- **Textos fixos (pt-BR):** "Nesta reunião", "Sobre a gravação", "Resumo executivo", "Tarefas",
  "Pontos técnicos", "Decisões tomadas", "Dúvidas em aberto", "Transcrição completa",
  "Quem falou quando", "Não identificado", "Sem prazo", "Nenhum item identificado.",
  "Reunião de 18 de novembro de 2026, às 16:23".

## Foco da revisão

Situações que o spec não detalha e que mais provavelmente afetariam o uso real (cada uma tem teste na
tarefa indicada):

1. **O Claude devolve o horário em outro formato** (`12:45`, `00:12:45.300`): deve ser aceito, e não
   descartado (Tarefas 1 e 2).
2. **Gravação sem falas reconhecidas** (silêncio ou falha da diarização, `.txt` vazio ou só com
   `Falante ?`): o relatório sai sem barra e sem erro de divisão por zero (Tarefas 4 e 5).
3. **Transcrição ou resposta do Claude contendo HTML ou `{{ }}`:** aparece como texto e nunca é
   executado (Tarefa 5).
4. **`.json` antigo ou corrompido:** um `.txt` refeito depois do `.json`, ou um `.json` inválido,
   leva a chamar o Claude de novo, sem travar o processamento (Tarefa 3).
5. **Regerar um relatório que já existe:** sobrescreve o mesmo arquivo, sem criar cópias, e usa a
   duração guardada no `.json` quando o áudio já saiu de `Entrada` (Tarefa 5).

---

### Tarefa 1: Leitura das falas (`falas.py`) e base de testes — T13

**Arquivos:**
- Criar: `falas.py`, `requirements-dev.txt`, `pytest.ini`, `tests/conftest.py`, `tests/test_falas.py`

**Interfaces:**
- Produz:
  - `@dataclass(frozen=True) class Fala`, com `inicio: int` (segundos), `rotulo: str` e `texto: str`;
  - `ler_falas(texto: str) -> list[Fala]`;
  - `para_segundos(hora: str | None) -> int | None`.
- Fixtures em `tests/conftest.py`:
  - `TXT_EXEMPLO` (3 linhas, abaixo);
  - `bruto_valido() -> dict` (dados no formato do `ESQUEMA` da Tarefa 2);
  - `pastas(tmp_path, monkeypatch)`, que aponta `config.BASE_DIR/ENTRADA/BRUTAS/NOTAS/PROCESSADOS/LOGS`
    para `tmp_path`, cria as pastas e devolve `tmp_path`.

- [ ] **Passo 1: Preparar o ambiente**

Rodar `git switch -c feat/relatorio-html`, depois `venv/bin/pip install pytest`. Criar:
- `requirements-dev.txt` com a linha `pytest==<versão instalada>`;
- `pytest.ini` com `[pytest]`, `testpaths = tests` e `pythonpath = .`.

`TXT_EXEMPLO`:
```
[00:00:00] Falante 1: Bom dia, vamos fechar o deploy.
[00:01:35] Falante 2: Eu subo o deploy até sexta.
[00:02:15] Falante 1: Fechado.
```

`bruto_valido()`:
- participantes `[{"rotulo": "Falante 1", "nome": "Ana"}, {"rotulo": "Falante 2", "nome": null}]`;
- 1 tarefa (`responsavel` = "Falante 2", `prazo` = "sex., 20/11", `momento` = "00:01:35");
- 1 ponto técnico (`momento` = "00:01:35");
- 1 decisão (`momento` = "00:02:15");
- `duvidas` = `[]`.

- [ ] **Passo 2: Escrever os testes que falham** (`tests/test_falas.py`)

```python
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
```

- [ ] **Passo 3:** Rodar `venv/bin/pytest tests/test_falas.py -v`. Esperado: FAIL
  (`ModuleNotFoundError: falas`).
- [ ] **Passo 4: Implementar `falas.py`**

Regex da linha: `^\[(\d{2}):(\d{2}):(\d{2})\] (.+?): (.*)$`, onde o rótulo vai até o primeiro `": "`.
Regex do horário: `^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[.,]\d+)?$`.

- [ ] **Passo 5:** Rodar `venv/bin/pytest -v`. Esperado: 3 passed.
- [ ] **Passo 6:** Sugerir o commit `test: base do pytest e leitura das falas (T13)`.

---

### Tarefa 2: Esquema e normalização dos dados (`notas.py`) — T13

**Arquivos:**
- Criar: `notas.py`, `tests/test_notas.py`

**Interfaces:**
- Usa: `Fala` e `para_segundos` (Tarefa 1).
- Produz:
  - `ESQUEMA: dict`, um JSON Schema com todos os campos obrigatórios e `additionalProperties: false`.
    Os limites de tamanho ficam só em `description` (sem `maxLength`).
  - Dataclasses:

    | Classe | Campos |
    |---|---|
    | `Item` | `texto: str`, `momento: int \| None` |
    | `Tarefa` | `descricao: str`, `responsavel: str \| None`, `rotulo_responsavel: str \| None`, `prazo: str \| None`, `momento: int \| None` |
    | `PontoTecnico` | `tema: str`, `detalhe: str`, `momento: int \| None` |
    | `Notas` | `titulo: str`, `nomes: dict[str, str]`, `resumo: str`, `tarefas: list[Tarefa]`, `pontos_tecnicos: list[PontoTecnico]`, `decisoes: list[Item]`, `duvidas: list[Item]` |

  - `ajustar_momento(momento: str | None, falas: list[Fala], duracao: float | None) -> int | None`
  - `normalizar_notas(bruto: dict, falas: list[Fala], data_reuniao: datetime, duracao: float | None = None) -> Notas`.
    Levanta `ValueError` se faltar campo ou o tipo estiver errado.

Regras de `ajustar_momento`:
- devolve `None` se o horário for inválido, se não houver falas, ou se for maior que `duracao`
  (quando informada);
- caso contrário, devolve o `inicio` da última fala com `inicio <= horário`;
- se o horário vier antes da primeira fala, devolve a primeira.

Regras de `normalizar_notas`:
- `strip()` em todos os textos; itens com texto vazio são descartados;
- `nomes` só inclui rótulos que existem nas falas e têm nome;
- o responsável é comparado, sem diferenciar maiúsculas, com os nomes e rótulos dos participantes:
  - se casar, `rotulo_responsavel` = o rótulo e `responsavel` = o nome (ou o rótulo, se não houver
    nome);
  - se não casar, mantém o texto e `rotulo_responsavel` = `None`;
- título vazio vira `f"Reunião de {data_reuniao:%d/%m/%Y}"`.

- [ ] **Passo 1: Escrever os testes que falham** (`tests/test_notas.py`)

```python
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

def test_titulo_vazio_vira_padrao(bruto_valido):
    bruto_valido["titulo"] = "  "
    assert normalizar_notas(bruto_valido, FALAS, DATA).titulo == "Reunião de 18/11/2026"

def test_campo_faltando_levanta_valueerror(bruto_valido):
    del bruto_valido["resumo"]
    with pytest.raises(ValueError):
        normalizar_notas(bruto_valido, FALAS, DATA)

def test_esquema_exige_todas_as_secoes():
    assert set(ESQUEMA["required"]) == {"titulo", "participantes", "resumo", "tarefas",
                                        "pontos_tecnicos", "decisoes", "duvidas"}
```

- [ ] **Passo 2:** Rodar `venv/bin/pytest tests/test_notas.py -v`. Esperado: FAIL (`notas` não existe).
- [ ] **Passo 3:** Implementar `notas.py` com as interfaces e regras acima.
- [ ] **Passo 4:** Rodar `venv/bin/pytest -v`. Esperado: todos passam.
- [ ] **Passo 5:** Sugerir o commit `feat: esquema e normalização dos dados da reunião (T13)`.

---

### Tarefa 3: Chamada ao Claude e `Brutas/<nome>.json` — T13

**Arquivos:**
- Criar: `prompt_dados.md`, `tests/test_analise.py`
- Modificar: `analise.py` (somar funções novas; o caminho `.md` atual fica intacto até a Tarefa 7)

**Interfaces:**
- Usa: `ler_falas` (Tarefa 1); `ESQUEMA` e `normalizar_notas` (Tarefa 2).
- Produz (em `analise.py`):
  - `PROMPT_DADOS = config.PROJETO_DIR / "prompt_dados.md"`
  - `_extrair_notas(saida: str, codigo: int) -> dict`: lê o JSON da CLI e devolve
    `structured_output`, ou `json.loads(result)`. Erro → `ErroAnalise`.
  - `_chamar_claude_dados(texto: str, data: datetime) -> dict`
  - `caminho_dos_dados(transcricao: Path) -> Path`: devolve `config.BRUTAS / f"{transcricao.stem}.json"`.
  - `dados_reaproveitaveis(transcricao: Path) -> dict | None`: devolve o envelope se o `.json` for
    válido, tiver `versao == 1` e for mais novo que o `.txt`; senão `None`.
  - `gerar_dados(transcricao: Path, data: datetime | None = None, duracao: float | None = None, arquivo_origem: str | None = None) -> Path`

Formato do envelope gravado (escrita atômica):
```json
{"versao": 1, "data_reuniao": "2026-11-18T16:23:00", "duracao": 2280.0,
 "arquivo_origem": "reuniao.mp3", "notas": {"...": "dados do Claude, como vieram"}}
```

Entrada enviada ao Claude pela stdin:
```
Data da reunião: quarta-feira, 18/11/2026.

<transcricao>
...
</transcricao>
```

Comportamento de `gerar_dados`:
- reaproveita o envelope se `dados_reaproveitaveis` devolver algo;
- se o envelope reaproveitado não tem duração e ela foi informada agora, grava a duração nele;
- senão, chama o Claude e passa o resultado por `normalizar_notas` só para validar
  (`ValueError` → `ErroAnalise`);
- registra no log quantos itens vieram e quantos horários foram descartados;
- grava o envelope.

**`prompt_dados.md`:** o texto do `prompt.md` atual, com a seção "Saída" trocada pelas regras da
seção 6.2 do spec:
- ordem por importância (tarefas e pontos técnicos) e ordem da reunião (decisões e dúvidas);
- prazo relativo convertido com a data da reunião;
- `momento` = horário da linha onde o assunto aparece;
- `responsavel` = nome ou rótulo do falante, ou quem foi citado;
- seção vazia = lista vazia.

- [ ] **Passo 1: Escrever os testes que falham** (`tests/test_analise.py`; trocar
  `_chamar_claude_dados` por um *stub* que conta as chamadas)

```python
def test_extrair_notas_usa_structured_output():
    saida = json.dumps({"subtype": "success", "is_error": False, "result": "", "structured_output": {"titulo": "t"}})
    assert _extrair_notas(saida, 0) == {"titulo": "t"}

def test_extrair_notas_cai_para_result():
    saida = json.dumps({"subtype": "success", "is_error": False, "result": '{"titulo": "t"}'})
    assert _extrair_notas(saida, 0) == {"titulo": "t"}

@pytest.mark.parametrize("saida,codigo", [("não é json", 0), (json.dumps({"is_error": True, "subtype": "error"}), 1)])
def test_extrair_notas_erro(saida, codigo):
    with pytest.raises(ErroAnalise):
        _extrair_notas(saida, codigo)

def test_gerar_dados_reaproveita_e_refaz_quando_preciso(pastas, bruto_valido, monkeypatch):
    # 1ª chamada → 1 chamada ao Claude, envelope com versao 1
    # 2ª chamada → continua 1 (reaproveitou)
    # .txt tocado depois do .json (os.utime) → 2 chamadas
    # .json corrompido ("{") → 3 chamadas, sem exceção
    ...

def test_gerar_dados_resposta_invalida_vira_erro_e_nao_grava(pastas, monkeypatch):
    # stub devolve {"titulo": "x"} → ErroAnalise; .txt continua lá; .json não existe
    ...
```

- [ ] **Passo 2:** Rodar `venv/bin/pytest tests/test_analise.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** Implementar as funções acima, escrever o `prompt_dados.md` e incluir no CLI do
  `analise.py` a opção `--dados`, que só gera o `.json` e imprime o caminho e o resumo de validação.
- [ ] **Passo 4:** Rodar `venv/bin/pytest -v`. Esperado: todos passam.
- [ ] **Passo 5: Verificar o "Pronto quando" da T13** com o Claude de verdade:
  `venv/bin/python analise.py --dados ~/Transcricoes/Brutas/reuniao_2026-11-18_162337.txt`.
  Esperado:
  - um `.json` com as 7 seções;
  - o resumo do log com 0 horários descartados (ou, se houver descartes, a lista deles, para
    analisarmos juntos).

  Mostrar ao usuário o JSON e esperar a confirmação.
- [ ] **Passo 6:** Marcar `### T13 ✅` no PRD e sugerir o commit
  `feat: dados estruturados do claude -p com --json-schema (T13)`.

---

### Tarefa 4: Cálculos do relatório (`relatorio.py`, parte 1) — T14

**Arquivos:**
- Criar: `relatorio.py`, `tests/test_relatorio_calculos.py`

**Interfaces:**
- Usa: `Fala` (Tarefa 1).
- Produz:
  - `@dataclass class Falante`, com `rotulo: str`, `nome: str | None`, `cor: int`, `segundos: float` e
    `pct: int`. `cor` é o índice de 0 a 7, ou -1 para `Falante ?`.
  - `@dataclass class Segmento`, com `cor: int`, `inicio_pct: float`, `largura_pct: float` e
    `titulo: str` (texto do tooltip).
  - `duracao_do_audio(audio: Path) -> float | None`: roda
    `ffprobe -v error -show_entries format=duration -of csv=p=0`; em falha, `None`.
  - `porcentagens(valores: list[float]) -> list[int]`: método dos maiores restos; soma 100 quando o
    total é maior que 0.
  - `montar_falantes(falas: list[Fala], duracao: float | None, nomes: dict[str, str]) -> tuple[list[Falante], list[Segmento], float]`:
    o 3º valor é a duração efetiva.
  - `marcas_de_tempo(duracao: float) -> list[tuple[float, str]]`
  - `formatar_momento(segundos: int, longa: bool) -> str`

Regras:
- **Falantes** na ordem da primeira fala.
- **Cada fala** vai até o início da próxima; a última vai até `duracao`.
- **Sem `duracao`:** a última fala recebe a média das anteriores (mínimo 1 s), e a duração efetiva é
  `inicio da última + essa média`.
- **Marcas de tempo:**
  - intervalo = o menor de 5, 10, 15, 30 e 60 min com `duracao / intervalo <= 5`;
  - marcas em `0, k·intervalo < duracao`, mais a marca final em 100%;
  - descartar a marca anterior à final se ficar a menos de 8% dela;
  - rótulos: `"0"`, `"N min"`, `"H h"` ou `"H h MM"`.

- [ ] **Passo 1: Escrever os testes que falham**

```python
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

def test_montar_falantes_sem_falas_e_sem_duracao():
    assert montar_falantes([], None, {}) == ([], [], 0.0)

def test_marcas_de_tempo():
    assert [r for _, r in marcas_de_tempo(2280)] == ["0", "10 min", "20 min", "30 min", "38 min"]
    assert [r for _, r in marcas_de_tempo(7200)] == ["0", "30 min", "1 h", "1 h 30", "2 h"]
    assert [r for _, r in marcas_de_tempo(180)] == ["0", "3 min"]

def test_formatar_momento():
    assert formatar_momento(765, False) == "12:45"
    assert formatar_momento(3723, True) == "1:02:03"

def test_duracao_do_audio(monkeypatch):
    # subprocess.run trocado: stdout "2280.5\n" → 2280.5; CalledProcessError/OSError → None
    ...
```

- [ ] **Passo 2:** Rodar `venv/bin/pytest tests/test_relatorio_calculos.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** Implementar as funções em `relatorio.py`.
- [ ] **Passo 4:** Rodar `venv/bin/pytest -v`. Esperado: todos passam.
- [ ] **Passo 5:** Sugerir o commit `feat: cálculos do relatório: falantes, barra e marcas (T14)`.

---

### Tarefa 5: Template, fonte e renderização (`relatorio.py`, parte 2) — T14

**Arquivos:**
- Criar: `templates/relatorio.html.j2`, `templates/fontes/AtkinsonHyperlegibleNext-latin.woff2`,
  `templates/fontes/OFL.txt`, `tests/test_relatorio_render.py`
- Modificar: `config.py` (somar `TEMPLATES = PROJETO_DIR / "templates"` e
  `FONTE_RELATORIO = TEMPLATES / "fontes" / "AtkinsonHyperlegibleNext-latin.woff2"`), `relatorio.py`

**Interfaces:**
- Usa: `Notas` e `normalizar_notas` (Tarefa 2); cálculos da Tarefa 4; `ler_falas` (Tarefa 1).
- Produz:
  - `nome_do_relatorio(stem: str, data: datetime) -> str`: devolve `f"{data:%Y-%m-%d_%H%M}_{stem}.html"`.
  - `renderizar(notas: Notas, falas: list[Fala], *, data_reuniao: datetime, duracao: float | None, arquivo_origem: str | None, gerado_em: datetime) -> str`
  - `gerar_html(dados_json: Path, destino: Path | None = None) -> Path`:
    - lê o envelope e o `.txt` de mesmo nome na mesma pasta;
    - normaliza e renderiza;
    - grava de forma atômica em `destino` ou em `config.NOTAS / nome_do_relatorio(...)`.
  - CLI: `venv/bin/python relatorio.py Brutas/<nome>.json` gera o relatório de novo e imprime o
    caminho.

Contrato do template (a referência visual é o protótipo; o que segue é obrigatório):
- **Estrutura:**
  - `lang="pt-BR"` e a meta CSP das restrições globais;
  - `<aside>` com `<nav aria-label="Nesta reunião">` (links para `#sec-resumo`, `#sec-tarefas`,
    `#sec-tecnicos`, `#sec-decisoes`, `#sec-duvidas` e `#transcricao`, com as contagens) e um `<dl>`
    "Sobre a gravação";
  - o nome do arquivo de origem é cortado com "…", mantendo a extensão, e aparece completo no
    rodapé.
- **Tarefas:** `<table>` com `<caption class="sr-only">` e colunas Tarefa, Responsável (152 px),
  Prazo (104 px) e Momento (56 px). Uma *container query* esconde o `<thead>` e empilha as colunas
  quando a tabela tem menos de 680 px. O marcador do responsável usa a cor do falante, ou um contorno
  neutro quando ele não foi identificado.
- **Pontos técnicos:** `<dl>` com o tema em 196 px e o detalhe em `max-width: 70ch`, empilhados em
  telas estreitas.
- **Decisões e dúvidas:** marcadores quadrado cheio e círculo vazado. Toda seção vazia mostra
  "Nenhum item identificado.".
- **Barra:** segmentos com `position: absolute`, `left` e `width` em %, sem largura mínima, e
  `print-color-adjust: exact`. A legenda mostra nome, rótulo, minutos (`<1 min` quando der 0) e %.
- **Transcrição:** `<details id="transcricao">` fechado, com cada fala em `<li id="t-<segundos>">`,
  mostrando o nome do participante no lugar de "Falante N" quando ele é conhecido.
- **Duração:** com "~" na frente (ex.: "~38 min") quando não veio do áudio (`duracao is None`).
- **CSS:**
  - tokens de cor em `:root`, sobrescritos em `@media (prefers-color-scheme: dark)`;
  - classes `.f0` a `.f7` e `.fn` para as cores de falante;
  - `overflow-wrap: anywhere` e `min-width: 0` nos textos;
  - `@media print`: `break-inside: avoid` nos itens e `break-after: avoid` nos títulos.
- **JS embutido:**
  - clique em `a[href^="#t-"]` abre `#transcricao` antes da rolagem;
  - caixas de marcar salvas em `localStorage` com a chave
    `"relatorio:" + location.pathname + ":" + id`, dentro de `try/catch`;
  - `beforeprint`/`afterprint` abrem e restauram a transcrição.
- **Fonte:** `@font-face` com `src: url(data:font/woff2;base64,...) format("woff2")` e
  `font-weight: 200 800`. O base64 é lido de `config.FONTE_RELATORIO` uma única vez.

- [ ] **Passo 1: Baixar a fonte, com permissão do usuário**

Pedir autorização antes, informando arquivo, origem e tamanho:
- o woff2 do subconjunto `latin` de
  `https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@200..800` (pegar a URL
  `fonts.gstatic.com` do bloco `/* latin */`);
- o `OFL.txt` do repositório `googlefonts/atkinson-hyperlegible-next` (conferir o caminho no
  momento).

- [ ] **Passo 2: Escrever os testes que falham** (`tests/test_relatorio_render.py`)

Definições locais do arquivo de teste:
- `DATA = datetime(2026, 11, 18, 16, 23)`;
- `FALAS = ler_falas(TXT_EXEMPLO)`;
- `META = dict(data_reuniao=DATA, duracao=200.0, arquivo_origem="reuniao.mp3", gerado_em=DATA)`;
- fixture `notas_exemplo` = `normalizar_notas(bruto_valido, FALAS, DATA, 200.0)`;
- fixture `notas_vazias` = o mesmo, com `tarefas`, `pontos_tecnicos`, `decisoes` e `duvidas` vazias.

```python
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

def test_secoes_vazias(notas_vazias):
    assert renderizar(notas_vazias, FALAS, **META).count("Nenhum item identificado.") == 4

def test_texto_longo_nunca_e_cortado(notas_exemplo):
    notas_exemplo.pontos_tecnicos[0].detalhe = "palavra " * 400
    assert ("palavra " * 400).strip() in renderizar(notas_exemplo, FALAS, **META)

def test_links_de_horario(notas_exemplo):
    html = renderizar(notas_exemplo, FALAS, **META)   # a tarefa de bruto_valido tem momento 95
    assert 'href="#t-95"' in html and 'id="t-95"' in html

def test_sem_falas_nao_quebra(notas_vazias):
    html = renderizar(notas_vazias, [], data_reuniao=DATA, duracao=None, arquivo_origem=None, gerado_em=DATA)
    assert "Transcrição completa" in html

def test_gerar_html_sobrescreve_e_usa_duracao_do_json(pastas, bruto_valido):
    # envelope com duracao 2280.0 e sem áudio; gerar_html duas vezes → mesmo caminho,
    # 1 arquivo em Notas, "38 min" no HTML
    ...

def test_nome_do_relatorio():
    assert nome_do_relatorio("reuniao", DATA) == "2026-11-18_1623_reuniao.html"
```

- [ ] **Passo 3:** Rodar `venv/bin/pytest tests/test_relatorio_render.py -v`. Esperado: FAIL.
- [ ] **Passo 4:** Implementar `nome_do_relatorio`, `renderizar`, `gerar_html` e o CLI, e escrever o
  template. Ambiente Jinja: `FileSystemLoader(config.TEMPLATES)`, `autoescape=True`,
  `undefined=StrictUndefined`, `trim_blocks=True`, `lstrip_blocks=True`. Meses e dias da semana ficam
  em tuplas próprias, sem depender do `locale`.
- [ ] **Passo 5:** Rodar `venv/bin/pytest -v`. Esperado: todos passam.
- [ ] **Passo 6:** Sugerir o commit `feat: template HTML do relatório e renderização (T14)`.

---

### Tarefa 6: Dados exagerados e aprovação visual — T14

**Arquivos:**
- Criar: `tests/exagerado.py`, `tests/test_exagerado.py`

**Interfaces:**
- Usa: `renderizar` e `normalizar_notas`.
- Produz:
  - `dados_exagerados() -> tuple[str, dict]` (texto `.txt` e dados no formato do esquema);
  - `python -m tests.exagerado <destino.html>` grava o relatório exagerado.

Conteúdo de `dados_exagerados()`:
- 600 falas: 8 falantes, `Falante ?` e um nome de 60 caracteres;
- título de 200 caracteres;
- 25 tarefas: algumas com 400 caracteres, uma com uma palavra de 120 caracteres sem espaço, e
  responsáveis variados, inclusive `None`;
- 12 pontos técnicos, um com detalhe de 1.500 caracteres;
- `duvidas` = `[]`.

- [ ] **Passo 1: Escrever o teste que falha**

`test_exagerado_renderiza_tudo`: todas as 25 descrições aparecem inteiras no HTML,
`html.count('id="t-') == 600` e "Nenhum item identificado." aparece 1 vez.

- [ ] **Passo 2:** Rodar `venv/bin/pytest tests/test_exagerado.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** Implementar `tests/exagerado.py`.
- [ ] **Passo 4:** Rodar `venv/bin/pytest -v`. Esperado: todos passam.
- [ ] **Passo 5: Checagem visual** (arquivos na pasta temporária da sessão)
  1. Gerar o HTML exagerado e o HTML de uma reunião real (a da T13, via `relatorio.py`).
  2. Servir a pasta com `python3 -m http.server` e abrir no navegador do app.
  3. Em 375 px e em 1280 px, `document.documentElement.scrollWidth <= window.innerWidth` deve dar
     `true`.
  4. Conferir o modo escuro (`colorScheme: dark`).
  5. Gerar o PDF com `google-chrome --headless=new --print-to-pdf=<pasta>/r.pdf <arquivo>` e conferir
     se a transcrição saiu aberta e nada foi cortado.
- [ ] **Passo 6: Verificar o "Pronto quando" da T14.** Enviar os HTMLs e prints ao usuário e
  esperar a aprovação do visual. Ajustes pedidos voltam para o template, com os testes passando.
- [ ] **Passo 7:** Marcar `### T14 ✅` e sugerir o commit
  `test: relatório com dados exagerados e ajustes visuais (T14)`.

---

### Tarefa 7: Integração no fluxo automático — T15

**Arquivos:**
- Modificar:
  - `analise.py`: remover `_chamar_claude`, `SECOES`, `nome_da_nota` e a gravação do `.md`;
  - `observador.py:107`;
  - `config.py:36`: comentário de `NOTAS` passa a ser "relatórios finais em HTML".
- Renomear: `git rm prompt.md` e `git mv prompt_dados.md prompt.md`. `PROMPT_DADOS` sai;
  `config.PROMPT_ARQUIVO` volta a ser o único prompt.
- Testes: `tests/test_integracao.py`

**Interfaces:**
- Usa: `gerar_dados` (Tarefa 3); `duracao_do_audio` e `gerar_html` (Tarefas 4 e 5).
- Produz:
  - `gerar_nota(transcricao: Path, data: datetime | None = None, audio: Path | None = None) -> Path`,
    que devolve o `.html`;
  - CLI: `analise.py <txt> [--audio ARQUIVO] [--dados]`.

`gerar_nota` faz:
1. `duracao = duracao_do_audio(audio)` se houver áudio;
2. `gerar_dados(transcricao, data, duracao, audio.name if audio else None)`;
3. `gerar_html(json)`.

`observador.processar` chama `gerar_nota(txt, data=data, audio=arquivo)`.

- [ ] **Passo 1: Escrever os testes que falham**
  - `test_gerar_nota_cria_html_e_nenhum_md(pastas, bruto_valido, monkeypatch)`: com stubs em
    `_chamar_claude_dados` e `duracao_do_audio` (que devolve 2280.0), o retorno termina em `.html`,
    está em `config.NOTAS` e não há `*.md` em `Notas`.
  - `test_observador_passa_o_audio(pastas, monkeypatch)`: com stubs em `transcrever` e `gerar_nota`,
    `processar(arquivo)` chama `gerar_nota` com `audio == arquivo` e move o arquivo para
    `Processados`.
- [ ] **Passo 2:** Rodar `venv/bin/pytest tests/test_integracao.py -v`. Esperado: FAIL.
- [ ] **Passo 3:** Implementar as mudanças acima.
- [ ] **Passo 4:** Rodar `venv/bin/pytest -v`. Esperado: todos passam.
- [ ] **Passo 5: Verificar o "Pronto quando" da T15**
  1. Rodar `systemctl --user restart transcritor`.
  2. Copiar um áudio curto para `~/Transcricoes/Entrada/` com nome novo (por exemplo, uma cópia de
     um arquivo de `Processados`).
  3. Acompanhar `tail -f ~/Transcricoes/logs/transcritor.log` até aparecer "Concluído … nota: Notas/…html".
  4. Teste de falha: rodar `CLAUDE_BIN=/bin/false venv/bin/python analise.py <txt sem .json>`. Deve
     sair com código 1, registrar o erro no log, não gerar `.html` e manter o `.txt`. Depois, rodar
     sem a variável para gerar normalmente.

  Esperar a confirmação do usuário.
- [ ] **Passo 6:** Marcar `### T15 ✅` e sugerir o commit
  `feat: relatório HTML no fluxo automático (T15)`.

---

### Tarefa 8: Exemplo e documentação — T16

**Arquivos:**
- Criar: `exemplos/transcricao-exemplo.txt`, `exemplos/dados-exemplo.json`,
  `exemplos/relatorio-exemplo.html`, `docs/img/relatorio-exemplo.png`
- Modificar:
  - `README.md`: linhas 4, 16, 46–47, 58–59, 68, 81, 202, 219, 223–260 (troca o "Exemplo de nota"
    pelo print e o link do exemplo), 267, 287, 300–301 e a estrutura com os arquivos novos;
  - `install.sh`: linhas 131 e 259 ("notas" → "relatórios");
  - `docs/PRD.md`: seções 1, 4 (passo 7), 6 e 7;
  - `CLAUDE.md`: "Decisões técnicas" e armadilhas novas.

- [ ] **Passo 1: Montar a transcrição de exemplo.** `exemplos/transcricao-exemplo.txt` é o diálogo
  fictício da Opção B do protótipo (32 falas, 5 falantes), no formato
  `[hh:mm:ss] Falante N: texto`. Os rótulos ficam crus, para o Claude descobrir os nomes.
- [ ] **Passo 2: Gerar os dados e o relatório de exemplo**
  1. Copiar o `.txt` para `<pasta temporária>/Brutas/`.
  2. Rodar `TRANSCRICOES_DIR=<pasta temporária> venv/bin/python analise.py --dados <...>`.
  3. Ajustar `"duracao": 2280` no envelope.
  4. Rodar `relatorio.py` e copiar o `.json` e o `.html` para `exemplos/`.
- [ ] **Passo 3: Print para o README.** Rodar
  `google-chrome --headless=new --hide-scrollbars --window-size=1280,1800 --screenshot=docs/img/relatorio-exemplo.png exemplos/relatorio-exemplo.html`.
- [ ] **Passo 4: Atualizar a documentação.**
  - README:
    - Markdown → HTML;
    - nova seção com o print e o link do exemplo;
    - comando para regerar (`venv/bin/python relatorio.py ~/Transcricoes/Brutas/<nome>.json`);
    - testes (`venv/bin/pip install -r requirements-dev.txt && venv/bin/pytest`).
  - PRD: as mesmas trocas.
  - `CLAUDE.md`, armadilhas novas:
    - dados em `structured_output`;
    - CSP e nada externo no template;
    - regerar sem gastar o plano;
    - testes com pytest.
- [ ] **Passo 5: Verificar o "Pronto quando" da T16.**
  - O README mostra o print.
  - `git status` e `git diff --stat` só contêm código, documentação e o exemplo fictício.
  - `grep -ri` nos arquivos de `exemplos/` não encontra nomes de reuniões reais.

  Esperar a confirmação do usuário.
- [ ] **Passo 6:** Marcar `### T16 ✅` e sugerir o commit
  `docs: relatório de exemplo, README e PRD para o HTML (T16)`.
