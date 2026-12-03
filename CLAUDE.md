# Transcritor Automático de Reuniões (Linux e Windows)

Ferramenta pessoal que grava reuniões (microfone + áudio do sistema) com um atalho de teclado,
transcreve com WhisperX (português, com diarização via pyannote) e usa `claude -p` para gerar
um relatório em HTML (resumo, decisões, tarefas, pontos técnicos, dúvidas). Roda em segundo plano
observando `~/Transcricoes/Entrada`: no Linux como serviço de usuário do systemd; no Windows como
tarefa do Agendador de Tarefas (T18 a T24, branch `feat/multiplataforma`). Falta só a gravação do Linux
pelo `gravar.py` (tarefas 10 a 12 da T20), que precisa de uma máquina Linux; até lá o Linux usa o
`gravar.sh`.

Arquitetura: **núcleo único em Python** e **adaptadores por sistema** só para captura de áudio, aviso
na tela, atalho, segundo plano e instalação. A escolha do adaptador por `sys.platform` fica num único
ponto; o resto do código não pergunta em que sistema está.

## Fonte da verdade: `docs/PRD.md`

- **Leia `docs/PRD.md` inteiro no início de toda sessão**, antes de qualquer outra coisa.
- `docs/PRD.md` é a versão de trabalho (convertida de `docs/PRD.pdf`, o original). O status das
  tarefas é marcado no `.md`; o PDF não é editado.
- A próxima tarefa é a primeira da seção 8 sem `✅`. Exceção: na branch `feat/multiplataforma`, a
  próxima é a primeira entre T18 e T24 sem `✅` (a T17 é independente e pode ficar para depois).
- Os passos atômicos de T18 a T24 estão em `docs/plano-multiplataforma.md` (uma tarefa do plano =
  um commit).

## Padrão de código (obrigatório)

- Todo código **novo ou alterado** segue a skill
  [`padroes-de-desenvolvimento`](.claude/skills/padroes-de-desenvolvimento/SKILL.md): função principal
  como roteiro, uma responsabilidade por função e por linha, condicionais e laços em funções próprias,
  operações declarativas com funções nomeadas, no máximo 2 argumentos e nomes em português.
- Antes de entregar, fazer a revisão descrita na skill. Código existente que não for tocado não é
  reescrito só por estilo.

## Padrão de commits

- Conventional Commits em português: `tipo: descrição (Txx)`, com `feat`, `fix`, `refactor`, `test`,
  `docs`, `chore` ou `ci`. Ex.: `refactor: trava de instância única com filelock (T19)`.
- Um commit por tarefa atômica do plano; marcar o PRD num commit `docs: marca Txx no PRD`.

## Fluxo de trabalho (obrigatório)

1. Trabalhar **uma tarefa do PRD por vez** (T1, T2, ...), na ordem.
2. Antes de executar, **apresentar um plano curto e esperar aprovação** do usuário.
3. Ao terminar, verificar o critério **"Pronto quando"** da tarefa e mostrar ao usuário como testar.
4. **Só avançar depois que o usuário confirmar** que o teste passou.
5. Marcar a tarefa como concluída no PRD (ex.: `### T1 ✅ — Preparar o sistema`) e **sugerir uma
   mensagem de commit**. Commit/push só quando o usuário pedir.
   **Commits e PRs sem atribuição ao Claude:** não adicionar `Co-Authored-By: Claude ...` nem
   linhas "Generated with Claude Code" (decisão do usuário; vale sobre o padrão do Claude Code).
6. **Nunca colocar segredos** (token do Hugging Face etc.) no código nem no Git: usar `.env`
   (versionar só `.env.example`, sem valores).
7. Responder em português.

## Ambiente — Linux

- Linux Mint 22.3 (base Ubuntu 24.04 "noble"), PipeWire/PulseAudio.
- GPU NVIDIA GeForce RTX 3060, 12 GB VRAM (12288 MiB), compute capability 8.6.
- Driver NVIDIA 595.99.02; `nvidia-smi` reporta **CUDA 13.2** (versão máxima suportada pelo driver).
  O toolkit CUDA (`nvcc`) não está instalado e não é necessário: as wheels do PyTorch trazem o
  runtime CUDA próprio — escolher na T3 uma build de CUDA ≤ 13.2.
- Stack Python (T3, versões exatas em `requirements.txt`): whisperx 3.8.6, torch 2.8.0+cu128
  (WhisperX exige `torch~=2.8.0`), pyannote-audio 4.0.7, ctranslate2 4.9.0, faster-whisper 1.2.1.
  Instalar com `venv/bin/pip install -r requirements.txt`.
- **Armadilha conhecida:** `av` 19 é incompatível com o `decode_audio` do faster-whisper 1.2.1
  (`TypeError: ... 'metadata_errors'`). Sempre carregar áudio com `whisperx.load_audio()` (usa o
  ffmpeg CLI) e passar o array ao modelo — nunca passar o caminho do arquivo direto ao faster-whisper.
- Claude Code CLI standalone em `~/.local/bin/claude` (instalador oficial; caminho fixo, usar no
  serviço). Não usar o binário do app desktop (`~/.config/Claude/claude-code/<versão>/...`), que muda
  a cada atualização. Login compartilhado via `~/.claude/.credentials.json`.
- **Armadilha conhecida (T7):** `claude -p` rodado com cwd dentro do projeto carrega este CLAUDE.md
  (e lê o PRD). Ao gerar notas, rodar o subprocess com `cwd` fora do repositório (ex.: `~/Transcricoes`)
  e sem as variáveis `CLAUDECODE`/`CLAUDE_CODE_*` herdadas.
- **Transcrição sem rede:** o `config.py` (no topo, antes de qualquer import das bibliotecas) liga
  `HF_HUB_OFFLINE=1` e desliga telemetrias que vêm **ligadas por padrão**: pyannote 4
  (`PYANNOTE_METRICS_ENABLED=0`, ia para `otel.pyannote.ai`) e ONNX Runtime 1.31, usado pelo
  faster-whisper (`ORT_DISABLE_TELEMETRY=1`, ia para `mobile.events.data.microsoft.com`). Verificado
  com `strace`: 0 conexões externas na transcrição. Só o `claude -p` usa a rede. Para baixar modelos
  (instalação nova, T11, ou troca de modelo), rodar com `HF_HUB_OFFLINE=0`.
- VRAM medida na T6: transcrição large-v3 ~4,8 GB; alinhamento ~0,6 GB; diarização mostra pico de
  ~10 GB no `nvidia-smi`, mas é uso oportunista (com limite de 1,7 GB funciona igual, pico real
  ~1,6 GB). Não é risco de falta de memória.
- **Armadilha conhecida (T9):** a saída de áudio muda (HDMI, fone Bluetooth, Yeti...). Nunca fixar
  nomes de dispositivos: gravar com `-f pulse -i default` (microfone padrão) e
  `-f pulse -i @DEFAULT_MONITOR@` (monitor da saída padrão atual), testado com fone Bluetooth.
- **Armadilha conhecida (T9):** nunca gravar com nome visível dentro de `Entrada`: o ffmpeg passa
  10 s ou mais sem o arquivo crescer (grava em blocos) e o observador o pegaria pela metade. Gravar
  com nome oculto (`Entrada/.nome.mp3`, que o observador ignora) e renomear ao parar (`mv` atômico).
  Testado: após Ctrl+C no ffmpeg, o `;` seguinte (o `mv`) ainda roda no bash interativo.
- Gravação (T9): `gravar.sh` liga/desliga; atalho Cinnamon `Ctrl+Shift+Alt+F7` (atalho personalizado
  `custom0` em `org.cinnamon.desktop.keybindings`); log em `~/Transcricoes/logs/gravacao.log`.
  Armadilhas de teste: o PipeWire **não falha** com fonte inexistente (cai no microfone padrão) —
  para simular erro use `PULSE_SERVER=unix:/nao/existe`; e **não** troque `XDG_RUNTIME_DIR` (quebra o
  acesso ao áudio) — isole o estado com `GRAVACAO_ESTADO`. Em testes automáticos, use
  `GRAVACAO_MICROFONE=@DEFAULT_MONITOR@` para não gravar o microfone do usuário.
- Serviço (T10): `~/.config/systemd/user/transcritor.service` (`Restart=on-failure`, sobe no login),
  gerado pelo `install.sh` com os caminhos do projeto. O `observador.py` usa trava `flock` em
  `~/Transcricoes/.observador.lock`: nunca rodar um observador manual com o serviço ativo.
- Instalação (T11): `install.sh` (idempotente; `--sim`, `--sem-modelos`, `--sem-servico`,
  `--sem-atalho`) e `baixar_modelos.py` (libera a rede e carrega cada modelo uma vez). Para testar
  o instalador sem mexer no serviço/atalho reais, usar `--sem-servico --sem-atalho` numa cópia.
- Python 3.12 com venv (`venv/` na raiz do projeto, fora do Git).
- Comandos com `sudo` (ex.: `apt install`) são executados pelo usuário no terminal dele;
  o Claude informa o comando exato e depois verifica o resultado.

## Testes automáticos (T24)

- `.github/workflows/testes.yml` roda o `pytest` em `ubuntu-latest` e `windows-latest` a cada push e
  PR, instalando só o `requirements-testes.txt` (sem GPU, WhisperX nem Claude). Um job extra confere
  que o `requirements.txt` completo resolve no Linux (`pip install --dry-run`).
- Teste novo que importe outra biblioteca: acrescentá-la ao `requirements-testes.txt` (a versão vem do
  `requirements.txt` via `-c`). Testes que só valem num sistema usam `skipif`/`importorskip`.

## Ambiente — Windows

- Windows 11 Pro; mesma GPU (RTX 3060 12 GB), driver NVIDIA 610.88.
- Projeto em `C:\Users\<usuário>\projetos\IA\ia-transcription-tools`; pastas de trabalho em
  `C:\Users\<usuário>\Transcricoes`. O venv usa `venv\Scripts\python.exe` (não `venv/bin/python`).
- O Claude Code roda aqui com PowerShell (principal) e Git Bash. Comandos que pedem elevação
  (`winget` de programas do sistema) são executados pelo usuário; o Claude informa o comando exato.
- Antes da T18 faltavam Python, ffmpeg e Claude Code CLI; o WSL não está instalado (e não é usado).
- Instalados na T18 (pelo usuário): Python 3.12.10 (`%LOCALAPPDATA%\Programs\Python\Python312`, com o
  lançador `py`), ffmpeg 9.1 do winget (`Gyan.FFmpeg`, no PATH do usuário) e Claude Code 2.1.333 em
  `%USERPROFILE%\.local\bin\claude.exe`. O instalador **não** pôs essa pasta no PATH; o usuário criou
  `CLAUDE_HOME` e a acrescentou ao PATH à mão. O projeto não depende disso: usa o caminho fixo
  (`CLAUDE_BIN`). O `install.ps1` (T23) deve conferir o PATH e oferecer a correção.
- Venv: `py -3.12 -m venv venv` e `venv\Scripts\python.exe -m pip install -r requirements.txt
  -r requirements-dev.txt` (instala `torch 2.8.0+cu128` do índice do PyTorch).
- **Armadilha conhecida:** sem o **Microsoft Visual C++ Redistributable (x64)**, `import torch` falha
  com `WinError 126` em `c10.dll` e o `ctranslate2.dll` não carrega. Instalar com
  `winget install Microsoft.VCRedist.2015+.x64` (pede elevação; o usuário executa).
- **Armadilha conhecida (testes):** não fixar `/` em caminhos esperados; no Windows o `pathlib` usa `\`.
- **Armadilha conhecida:** `python` sem Python instalado abre o atalho da Microsoft Store. Desligar
  em Configurações → Aplicativos → Configurações avançadas → Aliases de execução.
- **Armadilha conhecida:** o `torch` do PyPI comum vem **sem GPU** no Windows; ele precisa vir do
  índice `https://download.pytorch.org/whl/cu128`. Os pacotes `nvidia-*-cu12` e `triton` só existem
  para Linux (no Windows o torch já traz o CUDA embutido).
- **Armadilha conhecida:** a codificação padrão do Windows é cp1252. Todo `subprocess` com
  `text=True` e toda leitura/escrita de texto precisam de `encoding="utf-8"` explícito.
- **Armadilha conhecida:** `fcntl` não existe no Windows (usar `filelock`), e o Windows não entrega
  `SIGTERM` nem `SIGINT` entre processos.
- **Armadilha conhecida:** sem o **Modo de Desenvolvedor** do Windows, o primeiro download dos modelos
  (`baixar_modelos.py`) falha com `WinError 1314` (privilégio para criar symlink). O aviso de symlink do
  Hugging Face diz que ele cai para cópias, mas os downloads em paralelo do `huggingface_hub` 0.36
  disputam o teste de suporte e uma thread tenta o symlink mesmo assim. Ligar em Configurações →
  Sistema → Para desenvolvedores → Modo de Desenvolvedor (também economiza disco no cache). Pode ser
  desligado depois do download: o Windows só exige o modo para criar symlinks, não para usá-los, e a
  transcrição roda sem rede. Só é preciso religar para baixar modelos de novo.
- **Armadilha conhecida:** o PowerShell 5.1 lê `.ps1` sem BOM como cp1252 e quebra com acentos: salvar
  os scripts `.ps1` (ex.: `install.ps1`, T23) em UTF-8 **com BOM**.
- Segundo plano (T22): tarefa `Transcritor` do Agendador, registrada por `segundo_plano_windows.ps1`
  (idempotente, `-Remover`), rodando `venv\Scripts\pythonw.exe observador.py`. Ela tem um gatilho no
  logon e outro que tenta iniciar a cada minuto (`IgnoreNew`): o "reiniciar se falhar" não age quando o
  programa morre depois de iniciado. Nunca rodar um observador manual com a tarefa ativa.
- **Armadilha conhecida (T22):** a prioridade padrão das tarefas do Agendador é 7 (abaixo do normal),
  que também baixa a de disco e memória e deixa a transcrição cerca de 4 vezes mais lenta. O script
  usa `-Priority 4`. A repetição de um gatilho de logon só começa no próximo logon, por isso existe o
  gatilho "uma vez" que repete.
- **Armadilha conhecida (T22):** o `pythonw.exe` do venv é um lançador que abre o Python real como filho.
  Ao parar a tarefa, o filho morre um instante depois e segura a trava; espere antes de iniciar de novo.
  Sem tela, o `config.py` troca `sys.stdout`/`sys.stderr` `None` por descarte e faz todo `subprocess`
  rodar com `CREATE_NO_WINDOW` (sem janelas piscando).
- Instalação (T23): `install.ps1` (idempotente; `-Sim`, `-SemModelos`, `-SemServico`, `-SemAtalho`).
  Para testar sem mexer na tarefa e no atalho reais, use `-SemServico -SemAtalho` numa cópia em pasta
  **curta** (ex.: `%TEMP%\ti`).
- **Armadilha conhecida (T23):** sem `LongPathsEnabled`, o Windows limita caminhos a 260 caracteres e o
  arquivo mais fundo do `torch` tem ~140 dentro do venv: com o projeto numa pasta de mais de ~100
  caracteres (ex.: o scratchpad do Claude), o pip falha com `No such file or directory`.
- O pyannote avisa `torchcodec is not installed correctly` no Windows: o `torchcodec` não acha as DLLs
  compartilhadas do FFmpeg (o ffmpeg do winget é estático). É inofensivo aqui, porque o áudio chega ao
  diarizador já carregado em memória por `whisperx.load_audio()`; nunca passe o caminho do arquivo.

## Decisões técnicas fixadas no PRD

- Modelo WhisperX `large-v3`, `compute_type=float16`, idioma `pt`; liberar memória da GPU após cada arquivo.
- Pastas: `~/Transcricoes/{Entrada,Brutas,Notas,Processados,logs}` (criadas automaticamente).
- Transcrição bruta no formato `[00:01:23] Falante 1: ...`.
- Relatório: `AAAA-MM-DD_HHMM_nome-do-arquivo.html` em `Notas` (T13 a T17), com Resumo executivo;
  Tarefas; Pontos técnicos; Decisões tomadas; Dúvidas em aberto; transcrição completa e player. Os
  dados vêm do Claude em JSON (`Brutas/<nome>.json`) e o `relatorio.py` monta o HTML.
- **Armadilha conhecida (T13):** com `--json-schema`, a resposta do `claude -p --output-format json`
  vem em `structured_output`, não em `result` (o `analise.py` lê os dois).
- **Armadilha conhecida (T14):** o template tem uma CSP que bloqueia tudo que é externo. Nada de CDN,
  fonte ou imagem da internet: CSS, JS e fonte ficam embutidos (a fonte vai em base64).
- Para mexer no visual, regere a partir dos dados já salvos, sem gastar o plano:
  `venv/bin/python relatorio.py ~/Transcricoes/Brutas/<nome>.json`. O exemplo fictício fica em
  `exemplos/` (o print do README em `docs/img/`); nunca versionar reuniões reais.
- `claude -p` chamado via `subprocess` com timeout e `--allowedTools` mínimo; em falha, registrar
  no log e manter a transcrição bruta.
- Observador com watchdog (sem polling), um arquivo por vez, mover para `Processados` após sucesso.
- Nunca versionar: `.env`, `venv/`, áudios/vídeos, transcrições, notas, logs.
