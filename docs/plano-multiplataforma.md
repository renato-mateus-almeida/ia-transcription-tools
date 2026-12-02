# Linux e Windows — Plano de implementação

> **Para quem executa:** implementar passo a passo, na ordem. Os passos com caixa (`- [ ]`) servem para
> acompanhar o andamento. Leia antes o `CLAUDE.md` (armadilhas do projeto) e a skill
> [`padroes-de-desenvolvimento`](../.claude/skills/padroes-de-desenvolvimento/SKILL.md).

**Objetivo:** o transcritor roda no Linux e no Windows a partir do mesmo código, sem perder nada do
que já funciona no Linux.

**Arquitetura:** núcleo único em Python (observar a pasta, transcrever, chamar o Claude, gerar o
relatório) e **adaptadores por sistema** só onde o sistema muda de verdade: capturar o áudio, avisar
na tela, criar o atalho de teclado, rodar em segundo plano e instalar. Quem decide qual adaptador usar
é um único ponto do código, que olha `sys.platform`. O resto do código nunca pergunta em que sistema
está.

| Parte | Linux | Windows |
|---|---|---|
| Observar `Entrada`, transcrever, Claude, relatório | Núcleo (igual) | Núcleo (igual) |
| Um único observador por vez | `filelock` (igual) | `filelock` (igual) |
| Capturar microfone + áudio do sistema | ffmpeg `-f pulse` (`default` + `@DEFAULT_MONITOR@`) | WASAPI: microfone padrão + loopback da saída padrão |
| Avisar na tela | `notify-send` | Notificação do Windows (toast) |
| Atalho `Ctrl+Shift+Alt+F7` | Cinnamon (`gsettings`) | Atalho `.lnk` com tecla de atalho |
| Segundo plano | serviço systemd do usuário | Agendador de Tarefas (ao fazer logon) |
| Instalador | `install.sh` | `install.ps1` |

**Tecnologias novas:** `filelock` (já instalado como dependência do Hugging Face; passa a ser
dependência direta), PyAudioWPatch (só Windows; captura WASAPI com loopback), uma biblioteca de
notificação do Windows (escolhida na tarefa 15). Nenhuma outra dependência nova sem aprovação.

| Tarefa do PRD | Tarefas deste plano |
|---|---|
| T18 — Dependências e ambiente no Windows | 1, 2, 2b, 3 |
| T19 — Núcleo portátil | 4, 5, 6, 7, 7b, 8 |
| T20 — Gravação modular (Linux) | 9, 10, 11, 12 |
| T21 — Gravação no Windows | 13, 14, 15, 16 |
| T22 — Segundo plano no Windows | 17, 18 |
| T23 — Instalador do Windows | 19, 20 |
| T24 — Documentação e testes nos dois sistemas | 21, 22, 23 |

## Restrições globais

- **Fluxo do `CLAUDE.md`:** uma tarefa do PRD por vez; plano curto e aprovação antes de começar; no
  fim, verificar o "Pronto quando" e mostrar como testar; só avançar depois que o usuário confirmar;
  marcar `✅` no PRD.
- **Uma tarefa deste plano = um commit.** Cada tarefa é atômica: deixa o projeto funcionando nos dois
  sistemas (ou, no mínimo, sem piorar o Linux) e cabe numa mensagem de commit só.
- **Commits:** Conventional Commits em português, no formato `tipo: descrição (Txx)`, com os tipos
  `feat`, `fix`, `refactor`, `test`, `docs`, `chore`. **Sugerir** a mensagem; commit e push só quando o
  usuário pedir; sem `Co-Authored-By` nem "Generated with Claude Code".
- **Branch `feat/multiplataforma`**, criada a partir de `main`. PR para `main` no fim da T24.
- **Padrão de código:** todo código **novo ou alterado** segue a skill `padroes-de-desenvolvimento`
  (roteiro na função principal, uma responsabilidade por função, no máximo 2 argumentos, nomes em
  português). O código existente que não for tocado não é reescrito só por estilo.
- **O Linux não pode regredir.** O serviço `transcritor` do Linux continua funcionando durante todo o
  desenvolvimento. O `gravar.sh` só é aposentado quando o `gravar.py` passar nos mesmos testes da T9
  (tarefa 12).
- **Nada de nomes de dispositivo fixos**, em nenhum sistema: sempre o microfone padrão e a saída
  padrão atual (armadilha da T9).
- **Nada de gravação com nome visível em `Entrada`**: grava com nome oculto (`.reuniao_….mp3`) e
  renomeia ao parar, nos dois sistemas.
- **Comandos de administrador** (`sudo apt`, `winget` que pede elevação) são executados pelo usuário;
  o Claude informa o comando exato e depois verifica o resultado.

---

## T18 — Dependências e ambiente no Windows

### Tarefa 1: programas do sistema no Windows

**Arquivos:** nenhum (só ambiente).

- [x] Usuário instala Python 3.12, ffmpeg, Microsoft Visual C++ Redistributable x64 e Claude Code
  (comandos `winget` e o instalador oficial), e faz login no Claude Code.
- [x] Desligar o atalho do Python da Microsoft Store, se ele ainda interceptar `python`.
- [x] Conferir: `nvidia-smi`, `python --version`, `ffmpeg -version` e `claude -p "diga olá"`.

**Commit:** nenhum.

### Tarefa 2: `requirements.txt` válido nos dois sistemas

**Arquivos:** `requirements.txt`.

- [x] Marcar como só Linux os pacotes que não existem para Windows: `nvidia-*-cu12` e `triton`
  (`; sys_platform == "linux"`).
- [x] Acrescentar no topo `--extra-index-url https://download.pytorch.org/whl/cu128`, para o Windows
  receber o `torch` com GPU (o do PyPI comum, no Windows, vem sem GPU).
- [x] Fixar `torch`, `torchaudio` e `torchvision` com o sufixo `+cu128` (a mesma build que o Linux já
  usa): se o pip tentar a versão sem GPU, a instalação falha em vez de passar em silêncio.
- [x] Fixar `colorama` só no Windows (o `click` e o `tqdm` dependem dele lá; o `pip freeze` do Linux
  não o listava).
- [x] Criar o `venv` no Windows e instalar o `requirements.txt` e o `requirements-dev.txt`.
- [x] Conferir no Windows: `torch.cuda.is_available()` é `True` e `import whisperx` funciona.
- [x] Conferir a resolução para Linux. Sem máquina Linux disponível, simulada no Windows com
  `uv pip compile requirements.txt --python-platform x86_64-manylinux_2_28 --python-version 3.12
  --index-strategy unsafe-best-match`: os 119 pacotes batem com os fixados, exceto o `torchcodec`,
  que no Linux vem como `0.7.0+cu128` do índice do PyTorch (mesma versão; o projeto não o usa direto).
- [ ] Pendente: conferir num Linux real com `venv/bin/pip install --dry-run -r requirements.txt` (a T24
  também cobre isso, porque o CI instala o `requirements.txt` no Linux).

**Commit:** `chore: requirements com marcadores por sistema (T18)`

### Tarefa 2b: quebras de linha por tipo de arquivo

**Arquivos:** novo `.gitattributes`.

- [x] `* text=auto`, `*.sh` sempre LF (CRLF quebra o bash no Linux), `*.ps1` CRLF e binários sem
  conversão.
- [x] Conferir com `git ls-files --eol` que nada no repositório tem CRLF e que os `.sh` ficam LF também
  na cópia de trabalho do Windows.

**Commit:** `chore: quebras de linha por tipo de arquivo (T18)`

### Tarefa 3: registrar o ambiente Windows no `CLAUDE.md`

**Arquivos:** `CLAUDE.md`.

- [x] Seção "Ambiente — Windows": versões do Windows, driver, Python, caminho do `claude.exe` e as
  armadilhas encontradas nas tarefas 1 e 2.

**Commit:** `docs: ambiente Windows no CLAUDE.md (T18)`

**Pronto quando (T18):** no Windows, `torch.cuda.is_available()` retorna `True` e `import whisperx`
funciona; no Linux, o `pip --dry-run` resolve as mesmas versões de antes.

---

## T19 — Núcleo portátil

### Tarefa 4: um único observador com `filelock`

**Arquivos:** novo `instancia_unica.py`, `observador.py`, `tests/test_instancia_unica.py`.

- [x] Teste primeiro: com a trava tomada, uma segunda tentativa não consegue tomá-la e informa o PID de
  quem está com ela.
- [x] Trocar `fcntl.flock` por `filelock`, mantendo o arquivo `~/Transcricoes/.observador.lock` e a
  mensagem com o PID.
- [x] A mensagem de "já existe um observador" indica o comando certo de cada sistema (sem citar só o
  `systemctl`).

**Commit:** `refactor: trava de instância única com filelock (T19)`

### Tarefa 5: texto em UTF-8 na conversa com o Claude

**Arquivos:** `analise.py`, `tests/test_analise.py`.

- [x] Teste primeiro: a chamada ao `claude -p` usa `encoding="utf-8"` (no Windows o padrão é cp1252 e
  estraga os acentos da transcrição).
- [x] Passar `encoding="utf-8"` explícito no `subprocess.run`.

**Commit:** `fix: UTF-8 explícito na chamada ao claude -p (T19)`

### Tarefa 6: caminho padrão do Claude Code por sistema

**Arquivos:** `config.py`, `tests/test_config.py`.

- [x] Teste primeiro: sem `CLAUDE_BIN` no `.env`, o caminho padrão é `~/.local/bin/claude` no Linux e
  `~/.local/bin/claude.exe` no Windows; com `CLAUDE_BIN`, vale o do `.env`.
- [x] Implementar a escolha num único lugar do `config.py`.

**Commit:** `feat: caminho padrão do Claude Code no Windows (T19)`

### Tarefa 7: encerramento limpo no Windows

**Arquivos:** `observador.py`.

- [x] No Windows não existe `SIGTERM` vindo do sistema: registrar só os sinais que o sistema entrega
  (no Windows, `SIGINT` e `SIGBREAK`), num único ponto.
- [x] Conferir que `Ctrl+C` encerra o observador nos dois sistemas e libera a trava.

**Commit:** `fix: encerramento do observador no Windows (T19)`

### Tarefa 7b: testes que não dependem do separador de caminho

**Arquivos:** `tests/test_relatorio_calculos.py` (e outros que aparecerem).

- [x] `test_duracao_do_audio` compara o caminho com `"/x/reuniao.mp3"`; no Windows o `pathlib` escreve
  `\x\reuniao.mp3`. Comparar com `str(Path(...))` do próprio teste, sem fixar o separador.
- [x] `pytest` inteiro passa no Windows (depois da tarefa 4, que remove o `fcntl`).

**Commit:** `test: caminhos independentes do sistema nos testes (T19)`

### Tarefa 8: ponta a ponta manual no Windows

**Arquivos:** nenhum (teste).

- [x] `pytest` passa no Windows (67 testes).
- [ ] Pendente: `pytest` no Linux (sem máquina Linux disponível; a T24 cobre isso no CI).
- [x] Baixar os modelos no Windows (`baixar_modelos.py`) e rodar `observador.py` à mão. Exigiu ligar
  o Modo de Desenvolvedor (`WinError 1314`, ver `CLAUDE.md`).
- [x] Copiar um áudio de teste para `Entrada` e conferir: `.txt` em `Brutas`, `.html` em `Notas`
  (com acentos corretos e o player tocando o áudio de `Processados`). Diálogo de 72 s gerado com a
  voz pt-BR do Windows: processado em 52 s; o usuário confirmou o player no navegador.

**Commit:** nenhum (se algo quebrar, vira uma tarefa de correção com o próprio commit).

**Pronto quando (T19):** os testes passam nos dois sistemas e um áudio jogado em `Entrada` no Windows
gera o relatório HTML sozinho, com o observador rodando à mão.

---

## T20 — Gravação modular (Linux)

O `gravar.sh` vira `gravar.py`. A lógica que não depende do sistema é escrita uma vez; só a captura e o
aviso mudam por sistema.

**Ordem ajustada (sem máquina Linux disponível):** a tarefa 9 vem primeiro; depois a T21 inteira, que
pode ser testada no Windows; em seguida as tarefas 10 e 11, com testes automáticos. A tarefa 12 (e o
"Pronto quando" da T20) espera um Linux de verdade. Até lá o `gravar.sh` continua sendo o atalho do
Linux, então nada regride.

**Desenho do núcleo:** parar é pedir por arquivo (`<estado>.parar`), não por sinal, porque o Windows
não entrega sinais entre processos; o guardião segura a trava `<estado>.lock` enquanto vive (o sistema
a solta se ele morrer), o que substitui o `pgrep`/`/proc` do `gravar.sh`; o limite de duração é
controlado pelo núcleo, não pelo `-t` do ffmpeg.

### Tarefa 9: núcleo da gravação

**Arquivos:** novo pacote `gravacao/` (`__init__.py`, `nucleo.py`), `tests/test_gravacao.py`.

- [x] Teste primeiro, com uma captura falsa: alternar liga e desliga; o arquivo nasce oculto e é
  renomeado ao parar; gravação vazia é descartada; gravações órfãs são recuperadas; o limite de
  duração encerra a gravação.
- [x] Implementar o estado da gravação (arquivo de estado, configurável por `GRAVACAO_ESTADO`), o nome
  oculto, a finalização com renomeação atômica e a recuperação de órfãs.
- [x] A captura e o aviso entram como objetos recebidos de fora (o núcleo não sabe qual é o sistema).

**Commit:** `feat: núcleo da gravação independente do sistema (T20)`

### Tarefa 10: adaptador de captura do Linux

**Arquivos:** novo `gravacao/linux.py`.

- [ ] Mesmo comando ffmpeg do `gravar.sh` (`-f pulse -i default` + `@DEFAULT_MONITOR@`, `amix`, MP3
  mono 16 kHz 64 kbps), respeitando `GRAVACAO_MICROFONE`, `GRAVACAO_SISTEMA` e `GRAVACAO_LIMITE`.
- [ ] Parar com `SIGINT` e, se não parar em 15 s, `SIGTERM` (igual ao `gravar.sh`).
- [ ] Aviso na tela com `notify-send`, sem falhar se ele não existir.

**Commit:** `feat: captura e aviso da gravação no Linux (T20)`

### Tarefa 11: ponto de entrada `gravar.py`

**Arquivos:** novo `gravar.py`, `gravacao/__init__.py`.

- [ ] `gravar.py` só encadeia: escolher os adaptadores do sistema e alternar a gravação.
- [ ] A escolha do adaptador por `sys.platform` fica num único lugar (`gravacao/__init__.py`).
- [ ] O processo que acompanha o ffmpeg continua vivo depois que o atalho termina (equivalente ao
  `setsid` do `gravar.sh`).

**Commit:** `feat: gravar.py como ponto de entrada da gravação (T20)`

### Tarefa 12: trocar o atalho do Linux e aposentar o `gravar.sh`

**Arquivos:** `install.sh`, remover `gravar.sh`.

- [ ] Repetir os testes da T9 com o `gravar.py` (duas vozes, fone Bluetooth, erro simulado com
  `PULSE_SERVER=unix:/nao/existe`, gravação esquecida até o limite).
- [ ] Só depois de passar: o `install.sh` aponta o atalho para `venv/bin/python gravar.py` e o
  `gravar.sh` é removido.

**Commit:** `refactor: atalho do Linux usa o gravar.py e remove o gravar.sh (T20)`

**Pronto quando (T20):** no Linux, o atalho inicia e para pelo `gravar.py`, a gravação tem as duas
vozes e todos os testes da T9 continuam passando.

---

## T21 — Gravação no Windows

### Tarefa 13: captura WASAPI do microfone e do áudio do sistema

**Arquivos:** novo `gravacao/windows.py`, `requirements.txt` (PyAudioWPatch só no Windows).

- [x] Gravar o microfone padrão e o loopback da saída padrão atual (sem nomes de dispositivo fixos).
- [x] Decidir no plano curto da tarefa como misturar as duas fontes em MP3: entregar o áudio ao ffmpeg
  durante a gravação, ou gravar dois WAV ocultos e misturar ao parar. Registrar a decisão e o motivo.
- [x] Respeitar o limite de duração e o nome oculto.

**Commit:** `feat: captura do microfone e do áudio do sistema no Windows (T21)`

### Tarefa 14: parar a gravação no Windows

**Arquivos:** `gravacao/windows.py`.

- [x] A segunda chamada do atalho encontra a gravação em andamento e pede que ela pare (o Windows não
  tem `SIGINT` entre processos: usar um sinal próprio, como um arquivo ou evento nomeado).
- [x] O MP3 fica completo e tocável depois de parar.

**Commit:** `feat: parar a gravação no Windows (T21)`

### Tarefa 15: aviso na tela no Windows

**Arquivos:** `gravacao/windows.py`, `requirements.txt` (se precisar de biblioteca).

- [x] Notificação do Windows ao iniciar, ao salvar e em erro, com os mesmos textos do Linux.

**Commit:** `feat: avisos da gravação no Windows (T21)`

### Tarefa 16: atalho de teclado no Windows

**Arquivos:** novo script de criação do atalho (usado depois pelo `install.ps1`).

- [x] Criar um atalho `.lnk` no Menu Iniciar com a tecla `Ctrl+Shift+Alt+F7`, rodando
  `venv\Scripts\pythonw.exe gravar.py` (sem janela de console).
- [x] Testar com a saída de áudio trocada durante a vida do computador (alto-falante, fone).

**Commit:** `feat: atalho de gravação no Windows (T21)`

**Pronto quando (T21):** no Windows, o atalho inicia e para, a gravação tem as duas vozes e o arquivo
aparece em `Entrada` só ao parar.

> Concluída. A mistura acontece durante a gravação: o Python soma o microfone e o loopback, no ritmo do
> microfone, porque o loopback não entrega nada no silêncio. O áudio do sistema é nivelado, porque o
> loopback vem depois do volume geral. O resultado vai direto ao ffmpeg, então o que já foi gravado
> toca mesmo se o computador cair. Por falta de máquina Linux, o `gravar.py` e o núcleo (`gravacao/nucleo.py`)
> subiram para a T21. A tarefa 14 virou o pedido de parada por arquivo do núcleo, comum aos dois
> sistemas. O atalho real foi testado com dispositivos diferentes: webcam C922 com monitor AOC, e
> Yeti com fone i2GO.

---

## T22 — Segundo plano no Windows

### Tarefa 17: tarefa agendada do observador

**Arquivos:** novo script de registro da tarefa (usado depois pelo `install.ps1`).

- [x] Tarefa do Agendador "ao fazer logon" do usuário, rodando `venv\Scripts\pythonw.exe observador.py`
  na pasta do projeto, com "reiniciar se falhar" e sem limite de tempo de execução.
- [x] Comandos equivalentes aos do systemd: ver estado, parar, iniciar, reiniciar, desativar.

> Feito em `segundo_plano_windows.ps1`. O "reiniciar se falhar" do Agendador só age quando a tarefa
> não consegue iniciar, e não quando o programa morre depois. Por isso há um segundo gatilho que tenta
> iniciar a cada minuto, com `IgnoreNew` (ignorado enquanto o observador roda). A repetição de um
> gatilho de logon só valeria a partir do próximo logon. Sem tela (`pythonw`), o `config.py` troca
> `sys.stdout`/`sys.stderr` `None` por descarte e faz todo `subprocess` (inclusive o ffmpeg do
> WhisperX) rodar com `CREATE_NO_WINDOW`, para não abrir janelas.

**Commit:** `feat: observador como tarefa agendada no Windows (T22)`

### Tarefa 18: teste de reinício

**Arquivos:** nenhum (teste).

- [x] Reiniciar o computador e conferir que o observador sobe sozinho.
- [x] Encerrar o processo à força e conferir que ele volta.

**Commit:** nenhum.

**Pronto quando (T22):** no Windows, o observador sobe após reiniciar o computador e volta sozinho se
for encerrado.

---

## T23 — Instalador do Windows

### Tarefa 19: `install.ps1`

**Arquivos:** novo `install.ps1`.

- [x] Mesmo comportamento do `install.sh`: idempotente, opções `-Sim`, `-SemModelos`, `-SemServico`,
  `-SemAtalho`.
- [x] Confere GPU, Python e ffmpeg (indica o comando `winget` do que faltar), cria o `venv`, cria o
  `.env` e pede o token sem mostrar na tela, oferece instalar o Claude Code, baixa os modelos, cria as
  pastas, registra a tarefa agendada e cria o atalho.

> Também confere o Visual C++ Redistributable, o tamanho do caminho do projeto (sem caminhos longos
> liberados, o pip falha no `torch` se a pasta passar de ~100 caracteres), o Modo de Desenvolvedor
> (antes de baixar modelos) e se a pasta do Claude está no PATH (oferece acrescentar no do usuário).
> O segundo plano e o atalho reaproveitam `segundo_plano_windows.ps1` e `atalho_windows.ps1`.

**Commit:** `feat: instalador do Windows (T23)`

### Tarefa 20: teste de instalação limpa

**Arquivos:** nenhum (teste).

- [x] Instalar numa cópia do projeto com `-SemServico -SemAtalho` e depois completo.
  (Cópia limpa em pasta curta: 7 min, venv novo com GPU; rodar de novo leva 9 s. Completo no projeto
  real: 63 s, nada refeito.)
- [ ] Seguir só o README e conferir que tudo funciona.

**Commit:** nenhum.

**Pronto quando (T23):** uma instalação limpa no Windows funciona seguindo só o README.

---

## T24 — Documentação e testes nos dois sistemas

### Tarefa 21: README com instruções por sistema

**Arquivos:** `README.md`.

- [ ] Requisitos, instalação, uso, comandos do segundo plano, solução de problemas e desinstalação,
  cada um com a parte do Linux e a do Windows.
- [ ] Tirar o aviso de "Windows em desenvolvimento".

**Commit:** `docs: README para Linux e Windows (T24)`

### Tarefa 22: testes automáticos nos dois sistemas

**Arquivos:** novo `.github/workflows/testes.yml`.

- [ ] GitHub Actions rodando o `pytest` em `ubuntu-latest` e `windows-latest` (os testes não usam GPU
  nem chamam o Claude; instalar só o necessário para eles).

**Commit:** `ci: testes no Linux e no Windows (T24)`

### Tarefa 23: fechamento

**Arquivos:** `docs/PRD.md`, `CLAUDE.md`.

- [ ] Marcar as tarefas no PRD e atualizar o `CLAUDE.md` com o que mudou.
- [ ] Abrir o PR de `feat/multiplataforma` para `main` (quando o usuário pedir).

**Commit:** `docs: marca T24 no PRD (T24)`

**Pronto quando (T24):** os testes automáticos passam nos dois sistemas e o README explica a
instalação e o uso no Linux e no Windows.
