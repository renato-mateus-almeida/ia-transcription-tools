# Alteração: relatório de reunião em HTML

> **Status:** proposta para aprovação (18/11/2026). Depois de aprovada, vira as tarefas T13 a T16
> do `docs/PRD.md`, executadas uma por vez, no fluxo de sempre (plano curto → aprovação → teste).

## 1. O que muda e por quê

Hoje cada reunião gera uma nota em Markdown (`Notas/AAAA-MM-DD_HHMM_nome.md`), escrita pelo
`claude -p` em texto livre. Com esta alteração, cada reunião passa a gerar um **relatório em HTML**,
sempre com o mesmo visual, baseado na **Opção B** do protótipo (documento com índice).

Motivos:

- **Uso próprio no trabalho:** reuniões de desenvolvimento em empresas. O relatório precisa dar uma
  visão geral rápida: resumo executivo primeiro, e tarefas e pontos técnicos com mais destaque.
- **Portfólio:** o projeto vai ser apresentado em vídeo no LinkedIn e talvez para empresas (essa
  apresentação fica para um próximo escopo). Por isso o relatório segue boas práticas de UX e
  acessibilidade.
- **Consistência:** o mesmo layout em todo relatório, independentemente de como o Claude escreveu.

## 2. Objetivos

1. Cada reunião processada gera `Notas/AAAA-MM-DD_HHMM_nome.html` **no lugar** do `.md`.
2. Visual idêntico em todos os relatórios: template fixo no repositório; o Claude entrega só dados.
3. Arquivo único e autocontido: abre sem internet e não faz nenhuma requisição externa.
4. Dados grandes não quebram o layout (seção 7).
5. Acessível e responsivo: contraste AA, uso por teclado, HTML semântico, de 375 px a telas largas,
   modo escuro automático e boa impressão (Ctrl+P → PDF).
6. Relatório de exemplo, com reunião fictícia, versionado no repositório para o README e o LinkedIn.

## 3. Fora do escopo

- Manter o `.md` em paralelo. As notas `.md` que já existem ficam como estão (sem migração).
- Apresentação da ferramenta para empresas (próximo escopo).
- Tocar o áudio a partir do relatório; envio para Notion, Obsidian ou Drive.
- Renomear a pasta `Notas`; notificação de "relatório pronto".

## 4. O que não pode acontecer

- O visual variar de um relatório para outro.
- O relatório acessar a internet ao abrir (fontes, CDN, analytics).
- Esconder conteúdo principal (tarefas, pontos técnicos, decisões, dúvidas) atrás de "ver mais" ou
  texto cortado. Só a transcrição completa fica recolhida.
- Inventar dados: horários, nomes ou prazos que não estão na transcrição.
- Perder a robustez atual: escrita atômica, transcrição bruta mantida em caso de falha,
  reaproveitamento na próxima tentativa, nenhum arquivo processado duas vezes.

## 5. Abordagens consideradas

**Como gerar o HTML**

| | Como funciona | A favor | Contra |
|---|---|---|---|
| **A (escolhida)** | O Claude devolve dados estruturados (JSON validado por `--json-schema`) e o Python preenche um template Jinja2 fixo | visual idêntico; responsável e prazo separados; metadados calculados pelo Python; escape automático; menos tokens | reescrever o `prompt.md` e parte do `analise.py` |
| B | O Claude continua em Markdown; o Python converte para HTML e encaixa no template | mudança menor | estrutura presa ao texto; o visual varia; validação frágil |
| C (descartada) | O Claude escreve o HTML inteiro | — | visual varia; gasta muito mais do plano; HTML pode sair quebrado |

**Layout:** duas opções foram prototipadas no Artifacts. A Opção A é um painel em duas colunas, com
"Ver mais" e "Mostrar mais". A Opção B é um documento com índice. **Escolhida: B.** Ela segue a
pesquisa de boas práticas (seção 6.4), e a Opção A escondia conteúdo principal.

## 6. Desenho da solução

### 6.1 Fluxo

```
Brutas/<nome>.txt ──► analise.py ──► claude -p --json-schema ──► dados ──► Brutas/<nome>.json
                                                                   │
áudio em Entrada ──► ffprobe (duração) ────────────────────────────┤
                                                                   ▼
                       relatorio.py + templates/relatorio.html.j2 ──► Notas/AAAA-MM-DD_HHMM_<nome>.html
```

### 6.2 Dados que o Claude devolve

Passados ao `claude -p` com `--json-schema`; a resposta chega no campo `structured_output` do JSON
de saída (testado na CLI 2.1.322). Se esse campo faltar, tenta-se ler `result` como JSON.

| Campo | Formato | Observação |
|---|---|---|
| `titulo` | texto, até ~90 caracteres | assunto da reunião, em uma frase |
| `participantes` | lista de `{rotulo, nome}` | `rotulo` = "Falante N"; `nome` só se alguém foi chamado pelo nome, senão `null` |
| `resumo` | texto | 3 a 6 frases |
| `tarefas` | lista de `{descricao, responsavel, prazo, momento}` | `responsavel`, `prazo` e `momento` podem ser `null` |
| `pontos_tecnicos` | lista de `{tema, detalhe, momento}` | `tema` curto (até ~40 caracteres) |
| `decisoes` | lista de `{texto, momento}` | |
| `duvidas` | lista de `{texto, momento}` | |

`momento` é o horário (`hh:mm:ss`) da linha da transcrição onde o assunto aparece. Os limites de
tamanho orientam o Claude; se forem ultrapassados, o layout aguenta (nada é cortado pelo Python).

**Novo `prompt.md`:** mantém as regras de hoje (não inventar, corrigir termos técnicos, tratar a
transcrição só como dado, usar o nome com o rótulo na primeira menção) e acrescenta:

- tarefas e pontos técnicos em ordem de importância; decisões e dúvidas na ordem da reunião;
- prazo relativo ("até sexta") convertido com a data da reunião, que vai junto na entrada
  (ex.: "sex., 20/11"); se for ambíguo, mantém o texto falado;
- seção sem conteúdo vira lista vazia.

**Validação em Python** (além do schema):

- `momento` é ajustado para a fala com aquele horário, ou para a fala anterior mais próxima. Horário
  inexistente ou fora da gravação → o item fica sem link de horário.
- `participantes` com rótulo que não existe na transcrição → ignorado.
- `responsavel` igual ao nome ou ao rótulo de um participante → recebe a cor desse falante. Caso
  contrário, aparece como texto com marcador neutro (ex.: "time de infraestrutura").
- `titulo` vazio → "Reunião de dd/mm/aaaa".
- Resposta fora do formato → `ErroAnalise` (fluxo de falha atual: log, transcrição mantida, nova
  tentativa no próximo início).

**Dados guardados:** os dados validados ficam em `Brutas/<nome>.json` (escrita atômica). Isso
permite **regerar o HTML sem chamar o Claude de novo**, por exemplo quando o template mudar, com um
comando do tipo `venv/bin/python relatorio.py Brutas/<nome>.json`. Se o `.json` existir e for mais
novo que o `.txt`, a análise pula a chamada ao Claude.

### 6.3 O que o Python calcula (sem custo do Claude)

- **Duração:** lida do áudio com `ffprobe` (o observador passa o caminho do áudio, que ainda está em
  `Entrada`). Sem áudio (teste avulso do `analise.py`), usa o horário da última fala e mostra
  "~38 min".
- **Falas e falantes:** linhas do `.txt` e rótulos distintos. Formato da linha:
  `[hh:mm:ss] Falante N: texto` (inclui `Falante ?`).
- **Barra "Quem falou quando":** cada fala vai do seu horário até o da próxima; a última vai até o
  fim da gravação. Tempo e porcentagem por falante, com as porcentagens somando 100.
- **Marcas de tempo da barra:** intervalo "redondo" conforme a duração (5, 10, 15, 30 ou 60 min).
- **Horários exibidos:** `mm:ss` em reuniões de menos de 1 h; `h:mm:ss` nas mais longas.
- **Transcrição completa:** vem do `.txt`, com o nome do participante no lugar de "Falante N" quando
  ele é conhecido.

### 6.4 Layout (Opção B)

```
┌───────────────────────────────────────────────────────────────────┐
│ ┌──────────────────┐  Reunião de 18 de novembro de 2026, às 16:23 │
│ │ Nesta reunião    │  Título da reunião (pode ocupar 3 linhas)    │
│ │ Resumo executivo │  ▇▇▇▆▆▇▇▇▇▆▆▇▇ Quem falou quando              │
│ │ Tarefas        9 │  ■ Ana (Falante 1) 19 min, 51%  ■ Falante 2 …│
│ │ Pontos técnicos 8│  ─────────────────────────────────────────── │
│ │ Decisões       4 │  Resumo executivo                            │
│ │ Dúvidas        2 │  3 a 6 frases, até ~70 caracteres por linha  │
│ │ Transcrição      │                                              │
│ │ Sobre a gravação │                                              │
│ └──────────────────┘                                              │
│ Tarefas 9                                       (largura total)   │
│ ☐ Descrição da tarefa ............... Responsável   Prazo  Momento│
│ Pontos técnicos 8                                                 │
│ Tema          Detalhe completo, sem cortes ............... ⏱ 28:10│
│ Decisões tomadas 4      (■ = decidido)                            │
│ Dúvidas em aberto 2     (○ = em aberto)                           │
│ ▸ Transcrição completa  32 falas, 38 min        (recolhida)       │
│ Rodapé: arquivo de origem, data de geração, ferramentas usadas    │
└───────────────────────────────────────────────────────────────────┘
```

- Página numa coluna centralizada de até 1080 px.
- A coluna lateral (índice e "Sobre a gravação") fica **só ao lado do topo**: título, barra e
  resumo. Da seção Tarefas para baixo, tudo ocupa a largura inteira (ajuste pedido no protótipo).
- No celular, o índice aparece depois do resumo, e não antes do título.

**Boas práticas aplicadas** (fontes na seção 11):

| Boa prática | Onde aparece |
|---|---|
| O mais importante primeiro (pirâmide invertida / BLUF) | resumo executivo logo abaixo do título |
| As pessoas leem pelos títulos (padrão "bolo em camadas") | títulos de seção claros, com contagem |
| Não esconder conteúdo principal; quebrar a linha em vez de cortar | só a transcrição fica recolhida |
| Página longa precisa de índice | "Nesta reunião", com contagem por seção |
| Ata: toda tarefa tem descrição, responsável e prazo | colunas fixas; "Não identificado" e "Sem prazo" em vez de vazio |
| Linhas de 50 a 75 caracteres | textos limitados a ~70 caracteres por linha |

### 6.5 Identidade visual

- **Fonte:** Atkinson Hyperlegible Next (Braille Institute, licença SIL OFL 1.1), criada para
  legibilidade. Pesos 400, 500, 700 e 800, embutida no HTML (woff2 em base64, subconjunto latino). O
  arquivo da licença vai para o repositório junto da fonte. Se não for usada, cai na fonte do
  sistema.
- **Cores (tema claro):**

  | Uso | Cor |
  |---|---|
  | Fundo | `#FFFFFF` |
  | Texto principal | `#18212D` |
  | Texto secundário | `#556070` |
  | Texto de detalhe | `#2F3A47` |
  | Linhas divisórias | `#DDE1DA` e `#E6E9E3` |
  | Foco do teclado | contorno 2 px `#2747A6` |
  | Falantes (cor só identifica falante) | `#2747A6`, `#CC7419`, `#8E5BB8`, `#2E8C7E`, `#B0436A` e mais 3 a definir; acima de 8 falantes, as cores se repetem |

- **Tema escuro:** automático pelo sistema (`prefers-color-scheme`), com as mesmas regras e cores
  reajustadas para contraste AA.
- **Marcadores:** caixa de marcar = tarefa; quadrado cheio = decisão; círculo vazado = dúvida.
- **Sem:** cartões com sombra, rótulos em caixa-alta, emoji.

### 6.6 Comportamentos

- **Horário clicável:** abre a transcrição (se estiver fechada) e rola até a fala.
- **Caixas de marcar:** o estado fica salvo só no navegador (`localStorage`, por arquivo). Se não
  der para salvar, elas funcionam sem guardar.
- **Impressão/PDF:** a transcrição abre sozinha ao imprimir; as cores da barra são preservadas;
  itens não se partem entre páginas; títulos ficam junto do conteúdo.
- **JavaScript mínimo, embutido e opcional:** todo o conteúdo aparece sem ele.
- **Bloqueio de rede:** `<meta http-equiv="Content-Security-Policy">` liberando só estilos, scripts e
  fontes embutidos (`default-src 'none'`). Mesmo que algum texto contenha um endereço, o navegador
  não busca nada.

## 7. Dados grandes

| Situação | Comportamento |
|---|---|
| Título longo | quebra em várias linhas (largura máxima ~30 caracteres do título) |
| Descrição de tarefa longa | quebra dentro da coluna; Responsável, Prazo e Momento têm largura fixa e não se movem |
| Palavra sem espaços (variável, URL, caminho) | quebra em qualquer ponto em vez de vazar (`overflow-wrap: anywhere`) |
| Detalhe técnico longo | aparece inteiro, com linhas de até ~70 caracteres |
| Muitos itens numa seção | a lista cresce para baixo; contagem no título e no índice |
| Muitos falantes | a legenda passa para a linha seguinte |
| Centenas de falas | a barra é desenhada por posição e largura em porcentagem, sem largura mínima; nunca transborda |
| Transcrição longa (2 h ou mais) | recolhida por padrão |
| Nome de arquivo enorme | cortado com "…" na lateral, mantendo a extensão; completo no rodapé |
| Nome de falante longo | quebra dentro da sua coluna na transcrição |
| Seção vazia | "Nenhum item identificado." e 0 no índice |
| Tela estreita (375 px) | colunas viram linhas; nada de rolagem horizontal |

Técnicas: `min-width: 0` em itens flex/grid, `overflow-wrap: anywhere`, *container query* na tabela
de tarefas (o cabeçalho some quando ela fica estreita), larguras de texto em `ch`. No template final,
as tarefas usam `<table>` de verdade (o protótipo usa lista por limitação do canvas).

## 8. Arquivos afetados

| Arquivo | Mudança |
|---|---|
| `prompt.md` | reescrito para devolver dados |
| `analise.py` | `claude -p` com `--json-schema`, validação, `Brutas/<nome>.json`, gravação do `.html` |
| `relatorio.py` (novo) | lê `.txt` + dados + metadados, calcula barra e tempos, renderiza o template; comando para regerar |
| `templates/relatorio.html.j2` (novo) | template da Opção B, com CSS e JS embutidos; Jinja2 com escape automático ligado |
| `templates/fontes/` (novo) | fonte Atkinson Hyperlegible Next + `OFL.txt` |
| `observador.py` | passa o caminho do áudio para a análise |
| `config.py` | caminho dos templates |
| `exemplos/` (novo) | transcrição fictícia (a do protótipo), dados e relatório de exemplo |
| `tests/` (novo) | testes das partes que não usam GPU nem Claude |
| `requirements-dev.txt` (novo) | `pytest` |
| `README.md`, `docs/PRD.md`, `CLAUDE.md` | "Markdown" → "HTML", novas tarefas, armadilhas novas |

Sem dependência nova de produção: Jinja2 3.1.6 já está no `requirements.txt`. O `ffprobe` vem com o
`ffmpeg`, já exigido.

## 9. Tarefas propostas para o PRD

- **T13 — Dados estruturados do Claude.** Novo `prompt.md`, chamada com `--json-schema`, validação
  e `Brutas/<nome>.json`.
  **Pronto quando:** uma transcrição de teste gera um JSON válido, com todas as seções, e todos os
  horários apontam para falas que existem.
- **T14 — Template HTML e renderização.** `templates/relatorio.html.j2`, fonte embutida,
  `relatorio.py`, cálculos da seção 6.3, regras da seção 7, modo escuro e impressão.
  **Pronto quando:** os dados de exemplo e um conjunto "exagerado" (títulos e textos enormes,
  8 falantes, centenas de falas, seções vazias) geram HTML que:
  - não referencia nada externo;
  - não tem rolagem horizontal em 375 px nem em 1280 px;
  - imprime bem;
  - tem o visual aprovado por você.
- **T15 — Integração no fluxo automático.** O `analise.py` gera o `.html`, o observador passa o
  áudio, os dados são reaproveitados e o `.md` deixa de ser gerado.
  **Pronto quando:** jogar um MP3 em `Entrada` gera o `.html` em `Notas` sozinho; uma falha do
  Claude mantém a transcrição e é refeita no próximo início.
- **T16 — Exemplo e documentação.** Relatório de exemplo em `exemplos/`, print no README, PRD e
  CLAUDE.md atualizados.
  **Pronto quando:** o README mostra o relatório de exemplo e nenhum dado real foi versionado.

## 10. Verificação

- **Testes automáticos (pytest)** das funções sem GPU e sem Claude:
  - leitura do `.txt`;
  - barra e porcentagens;
  - ajuste do `momento`;
  - escape de HTML (uma transcrição contendo `<script>`);
  - renderização com dados enormes.
- **Checagem do HTML gerado:**
  - nenhum `src`, `href` de recurso, `url()` ou `@import` externo;
  - capturas com o Chrome headless em 375 px e 1280 px para conferir o layout;
  - PDF pela impressão.
- **Teste de ponta a ponta:** MP3 em `Entrada` → `.html` em `Notas`.

## 11. Fontes da pesquisa

- NN/g: [pirâmide invertida](https://www.nngroup.com/articles/inverted-pyramid/),
  [padrões de leitura](https://nngroup.com/articles/text-scanning-patterns-eyetracking/),
  [leitura em F](https://www.nngroup.com/articles/F-shaped-pattern-reading-web-content/),
  [índice](https://nngroup.com/articles/table-of-contents),
  [links dentro da página](https://www.nngroup.com/articles/in-page-links-content-navigation/)
- GOV.UK: [acordeão](https://design-system.service.gov.uk/components/accordion),
  [detalhes recolhíveis](https://design-system.service.gov.uk/components/details)
- Corte e quebra de texto: [Basis](https://design.basis.com/text-truncate),
  [Carbon](https://carbondesignsystem.com/patterns/overflow-content),
  [Baymard](https://baymard.com/blog/truncation-design),
  [Primer](https://primer.style/product/components/data-table/guidelines),
  [SAP Fiori](https://www.sap.com/design-system/fiori-design-web/v1-136/foundations/interaction/wrapping-and-truncation),
  [Elastic EUI](https://eui.elastic.co/docs/components/tables/layout-guidelines/)
- Largura da linha: [Baymard](https://baymard.com/blog/line-length-readability)
- Atas de reunião: [Fellow](https://fellow.ai/blog/meetings/meeting-minutes-management),
  [Fathom](https://www.fathom.ai/learn/meeting-minutes)
- CSS para conteúdo variável: [Ahmad Shadeed](https://ishadeed.com/article/css-short-long-content/),
  [MDN](https://developer.mozilla.org/en-us/docs/Web/CSS/Guides/Text/Wrapping_breaking_text)
- Menus fixos: [Smashing Magazine](https://www.smashingmagazine.com/2023/05/sticky-menus-ux-guidelines/)

## 12. Ambiente de desenvolvimento

- **Skill `frontend-design`:** usada só para desenhar o template. Fica instalada no escopo `local`
  (`.claude/settings.local.json`, já ignorado pelo Git) e não vai para o GitHub.
- **Protótipo:** [Artifacts, privado](https://claude.ai/artifact/JyrgQiGvExyTBvRgyiwpM8).
  Cópia de referência da Opção B em `docs/prototipo/relatorio-opcao-b.dc.html`. Ela está no formato
  do canvas do Artifacts, não é o HTML final, e os dados são fictícios.

## 13. Decisões que tomei e você pode revisar

1. Guardar os dados em `Brutas/<nome>.json` para regerar o HTML sem chamar o Claude de novo.
2. Prazos relativos ("até sexta") convertidos em data usando o dia da reunião.
3. Estado das caixas de marcar salvo só no navegador.
4. Modo escuro automático e estilo próprio para impressão.
5. Bloqueio de rede no próprio HTML (Content-Security-Policy).
6. Duração lida do áudio com `ffprobe`.
7. Testes com `pytest` num `requirements-dev.txt` separado.
8. Exemplo do README feito com a reunião fictícia do protótipo.
9. Até 8 cores de falante; acima disso, elas se repetem.
