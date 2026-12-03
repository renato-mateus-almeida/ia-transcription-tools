# 🎙️ Transcritor Automático de Reuniões

> Aperte um atalho para gravar a reunião. Ao parar, receba a transcrição com os falantes
> identificados e um relatório em HTML com resumo, tarefas e decisões — com a transcrição feita
> **localmente, na sua GPU**.

![Python](https://img.shields.io/badge/python-3.10%E2%80%933.13-3776AB?logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Linux%20Mint%20%2F%20Ubuntu-87CF3E?logo=linuxmint&logoColor=white)
![Windows](https://img.shields.io/badge/Windows%2010%20%2F%2011-0078D4?logo=windows&logoColor=white)
![Testes](https://github.com/renato-mateus-almeida/ia-transcription-tools/actions/workflows/testes.yml/badge.svg)
![CUDA](https://img.shields.io/badge/GPU-NVIDIA%20CUDA-76B900?logo=nvidia&logoColor=white)
![WhisperX](https://img.shields.io/badge/WhisperX-large--v3-412991)
![Claude Code](https://img.shields.io/badge/relat%C3%B3rio-Claude%20Code-D97757?logo=anthropic&logoColor=white)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)

Ferramenta pessoal para Linux e Windows que grava reuniões (microfone **e** áudio do sistema), transcreve em
português com [WhisperX](https://github.com/m-bain/whisperX) — com marcação de tempo por palavra e
separação de falantes — e usa o [Claude Code](https://claude.com/claude-code) em modo não interativo
(`claude -p`) para gerar um relatório em HTML com resumo, tarefas, pontos técnicos, decisões e dúvidas
em aberto, ligados aos momentos da conversa. Veja o [exemplo](#exemplo-de-relatório).
Tudo roda em segundo plano e sobe no login: no Linux como serviço do systemd, no Windows como tarefa
do Agendador de Tarefas.

## Sumário

- [Como funciona](#como-funciona)
- [Destaques](#destaques)
- [Privacidade](#privacidade)
- [Requisitos](#requisitos)
- [Linux e Windows](#linux-e-windows)
- [Instalação](#instalação)
- [Uso](#uso)
- [Configuração](#configuração)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Decisões técnicas](#decisões-técnicas)
- [Testes](#testes)
- [Desempenho](#desempenho)
- [Solução de problemas](#solução-de-problemas)
- [Limitações](#limitações)
- [Roadmap](#roadmap)
- [Desinstalação](#desinstalação)
- [Licença e créditos](#licença-e-créditos)

## Como funciona

```mermaid
flowchart LR
    A["⌨️ Ctrl+Shift+Alt+F7<br/>gravar.sh / gravar.py"] -->|"microfone + áudio do sistema<br/>(ffmpeg)"| B[("Entrada")]
    C["📁 Áudio ou vídeo<br/>copiado à mão"] --> B
    B -->|"eventos de arquivo (watchdog)"| D["observador.py<br/>systemd / Agendador"]
    D --> E["transcricao.py<br/>WhisperX large-v3 + pyannote<br/>🔒 local, na GPU"]
    E -->|"[00:01:23] Falante 1: ..."| F[("Brutas")]
    F --> G["analise.py + relatorio.py<br/>claude -p → dados → HTML"]
    G --> H[("Notas")]
    D -->|"depois do sucesso"| I[("Processados")]
```

1. **Gravação** — o atalho `Ctrl+Shift+Alt+F7` inicia a gravação do microfone padrão misturado ao
   áudio que está tocando no computador; o mesmo atalho para. A gravação vai para `~/Transcricoes/Entrada`
   (no Windows, `%USERPROFILE%\Transcricoes\Entrada`).
2. **Detecção** — o observador em segundo plano percebe o arquivo novo por eventos do sistema de
   arquivos, sem varrer a pasta, e espera a cópia terminar.
3. **Transcrição local** — o WhisperX transcreve com o modelo `large-v3` (float16, na GPU), alinha cada
   palavra ao instante exato do áudio e o pyannote identifica quem falou quando. O resultado vai para
   `Brutas/` no formato `[00:01:23] Falante 1: ...`.
4. **Relatório** — o texto é enviado ao `claude -p` junto com as instruções de [`prompt.md`](prompt.md),
   que devolve os dados da reunião num formato validado (JSON, guardado em `Brutas/`). O
   [`relatorio.py`](relatorio.py) monta o HTML em `Notas/AAAA-MM-DD_HHMM_nome.html`, e o áudio original é
   movido para `Processados/`.

## Destaques

- **Um atalho, zero digitação** — notificações na tela ao iniciar, ao salvar e em caso de erro.
- **Áudio do sistema que acompanha você** — grava sempre a saída de áudio *atual* (HDMI, fone
  Bluetooth, USB…), sem nomes de dispositivo fixos.
- **Transcrição em português de qualidade** — Whisper `large-v3`, alinhamento por palavra
  (wav2vec2 em português) e separação de falantes (pyannote).
- **Relatório útil** — cinco seções fixas, cada item ligado ao momento da conversa e um player do
  áudio; o Claude corrige termos técnicos e nomes mal transcritos, sem inventar o que não está na conversa.
- **Feito para rodar sozinho** — sobe no login (serviço systemd do usuário no Linux, tarefa do
  Agendador no Windows), retoma o que ficou pendente e volta sozinho se cair.
- **Robusto** — um arquivo por vez, sem reprocessar; se só o relatório falhar, a transcrição é
  reaproveitada na próxima tentativa; gravações interrompidas são recuperadas; nunca dois observadores
  ao mesmo tempo.

## Privacidade

| Etapa | Onde acontece |
|---|---|
| Gravação, transcrição, alinhamento e separação de falantes | **No seu computador** (GPU). O áudio nunca sai da máquina. |
| Geração do relatório | O **texto** da transcrição é enviado ao Claude pelo `claude -p`, usando o seu plano. O HTML é montado no computador. |

Depois da instalação, a transcrição roda **sem acesso à rede**: o `config.py` liga o modo offline do
Hugging Face e desliga duas telemetrias que vêm **ativadas por padrão** nas bibliotecas — a do
pyannote 4 e a do ONNX Runtime (usado pelo faster-whisper). Isso foi verificado no Linux com `strace`:
zero conexões externas durante a transcrição. O `config.py` é o mesmo nos dois sistemas. Gravações, transcrições e relatórios nunca são versionados
(veja o [`.gitignore`](.gitignore)).

## Requisitos

| | Mínimo / testado |
|---|---|
| **Sistema** | Linux Mint 22 ou Ubuntu 24.04, com PipeWire ou PulseAudio; ou Windows 10/11 (testado: Windows 11) |
| **GPU** | NVIDIA com 8 GB de VRAM ou mais (testado: RTX 3060 12 GB), driver com CUDA ≥ 12.8 em `nvidia-smi` |
| **Disco** | ~15 GB (ambiente Python ~7,6 GB + modelos ~5,3 GB) |
| **Python** | 3.10 a 3.13 (testado: 3.12) |
| **Contas** | [Hugging Face](https://huggingface.co) (gratuita) e Claude Code com login |
| **Desktop** | Linux: Cinnamon para o atalho automático (em outros desktops, o atalho é criado à mão). Windows: qualquer |
| **Só no Windows** | Visual C++ Redistributable (x64), Modo de Desenvolvedor no primeiro download dos modelos e o projeto numa pasta de caminho curto |

Não é preciso instalar o CUDA Toolkit: o PyTorch traz o próprio runtime CUDA.

## Linux e Windows

O núcleo em Python (observar a pasta, transcrever, gerar o relatório) é o mesmo nos dois sistemas. Só muda
o que depende do sistema:

| Parte | Linux | Windows |
|---|---|---|
| Gravação (microfone + áudio do sistema) | `gravar.sh`: ffmpeg + PulseAudio/PipeWire | `gravar.py`: WASAPI com loopback |
| Atalho `Ctrl+Shift+Alt+F7` | Atalho personalizado do Cinnamon | Atalho no Menu Iniciar |
| Avisos na tela | `notify-send` | Notificações do Windows |
| Segundo plano, iniciando no login | Serviço `transcritor` do systemd | Tarefa `Transcritor` do Agendador |
| Instalador | `install.sh` | `install.ps1` |
| Pastas de trabalho | `~/Transcricoes` | `%USERPROFILE%\Transcricoes` |

Os testes automáticos rodam nos dois sistemas a cada envio ao GitHub
([`.github/workflows/testes.yml`](.github/workflows/testes.yml)).

## Instalação

### Antes de começar: Hugging Face

O modelo de separação de falantes exige aceitar os termos de uso (gratuito):

1. Crie um token do tipo **Read** em <https://huggingface.co/settings/tokens>.
2. Logado na mesma conta, aceite os termos em
   <https://huggingface.co/pyannote/speaker-diarization-community-1>.

### Instalação rápida (Linux)

No Windows, veja [Instalação no Windows](#instalação-no-windows).

```bash
git clone https://github.com/renato-mateus-almeida/ia-transcription-tools.git
cd ia-transcription-tools
./install.sh
```

O instalador pode ser executado quantas vezes quiser — ele só faz o que ainda falta:

1. confere a GPU, o Python e instala via `apt` o que faltar (`ffmpeg`, `git`, `python3-venv`,
   `pulseaudio-utils`, `libnotify-bin`) — pede a sua senha só se precisar;
2. cria o ambiente virtual e instala as dependências (a primeira vez baixa alguns GB);
3. cria o `.env` e pede o token do Hugging Face (digitado sem aparecer na tela);
4. oferece instalar o Claude Code, se ele não existir;
5. baixa os modelos uma única vez (~5 GB);
6. cria as pastas em `~/Transcricoes`;
7. instala e ativa o serviço `transcritor` (sobe a cada login);
8. cria o atalho `Ctrl+Shift+Alt+F7` no Cinnamon, sem mexer nos seus atalhos existentes.

| Opção | Efeito |
|---|---|
| `--sim` | Responde "sim" a todas as perguntas (não pede o token) |
| `--sem-modelos` | Não baixa os modelos agora |
| `--sem-servico` | Não instala o serviço systemd |
| `--sem-atalho` | Não cria o atalho de teclado |

> **Primeiro uso do Claude Code:** se ainda não fez login, rode `claude` uma vez no terminal e siga as
> instruções. O instalador avisa no final se isso estiver pendente.

<details>
<summary><b>Instalação manual, passo a passo</b></summary>

```bash
# 1. Pacotes do sistema
sudo apt install ffmpeg git python3-venv pulseaudio-utils libnotify-bin

# 2. Ambiente Python
python3 -m venv venv
venv/bin/pip install -r requirements.txt

# 3. Credenciais (edite o .env e preencha HF_TOKEN=)
cp .env.example .env && chmod 600 .env

# 4. Claude Code (e login, na primeira vez)
curl -fsSL https://claude.ai/install.sh | bash
claude

# 5. Modelos e pastas
venv/bin/python baixar_modelos.py
venv/bin/python config.py
```

**6. Serviço** — crie `~/.config/systemd/user/transcritor.service` (troque `/caminho/do/projeto`):

```ini
[Unit]
Description=Transcritor automático de reuniões
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
WorkingDirectory=/caminho/do/projeto
ExecStart=/caminho/do/projeto/venv/bin/python /caminho/do/projeto/observador.py
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=10
Nice=5

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now transcritor
```

**7. Atalho** — em *Configurações → Teclado → Atalhos → Atalhos personalizados*, adicione um atalho
com o comando `/caminho/do/projeto/gravar.sh` e a tecla `Ctrl+Shift+Alt+F7`.

</details>

### Instalação no Windows

Testado no Windows 11 com RTX 3060. Faça antes o passo [Antes de começar: Hugging Face](#antes-de-começar-hugging-face).

**1. Programas do sistema.** Instale o driver da NVIDIA (pelo site da NVIDIA ou pelo GeForce
Experience/NVIDIA App). Depois, rode no PowerShell cada comando abaixo. Alguns pedem permissão de
administrador.

```powershell
winget install Python.Python.3.12
winget install Gyan.FFmpeg
winget install Microsoft.VCRedist.2015+.x64
winget install Git.Git
```

Feche e abra o PowerShell de novo, para ele enxergar os programas novos.

**2. Modo de Desenvolvedor.** Ligue em *Configurações → Sistema → Para desenvolvedores → Modo de
Desenvolvedor*. Ele só é necessário para o primeiro download dos modelos (sem ele, o download falha
com `WinError 1314`) e pode ser desligado depois.

**3. Baixar o projeto e instalar.** Use uma pasta de caminho curto, como a sua pasta de usuário: o
Windows limita caminhos a 260 caracteres, e o PyTorch não instala dentro de uma pasta muito funda.

```powershell
cd $env:USERPROFILE
git clone https://github.com/renato-mateus-almeida/ia-transcription-tools.git
cd ia-transcription-tools
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1
```

O `-ExecutionPolicy Bypass` libera a execução só desse script, sem mudar a configuração do Windows.
Como no Linux, o instalador pode ser executado quantas vezes quiser e só faz o que ainda falta:

1. confere a GPU, o tamanho do caminho do projeto, o Python, o ffmpeg e o Visual C++. Se faltar algo,
   mostra o comando `winget` exato e para. Ele nunca roda nada como administrador;
2. cria o ambiente virtual e instala as dependências (a primeira vez baixa alguns GB);
3. cria o `.env` e pede o token do Hugging Face (digitado sem aparecer na tela);
4. oferece instalar o Claude Code, se ele não existir. Se a pasta dele não estiver no PATH, oferece
   acrescentá-la ao PATH do usuário;
5. baixa os modelos uma única vez (~5 GB);
6. cria as pastas em `%USERPROFILE%\Transcricoes`;
7. registra a tarefa agendada `Transcritor`, que roda o observador sem janela, sobe a cada logon e
   volta em até 1 minuto se for encerrada;
8. cria o atalho `Ctrl+Shift+Alt+F7` (um atalho no Menu Iniciar, em *Transcritor → Gravar reunião*).

| Opção | Efeito |
|---|---|
| `-Sim` | Responde "sim" a todas as perguntas (não pede o token) |
| `-SemModelos` | Não baixa os modelos agora |
| `-SemServico` | Não registra a tarefa agendada |
| `-SemAtalho` | Não cria o atalho de teclado |

**4. Login no Claude Code.** Se o instalador avisar que ainda falta o login, rode uma vez e siga as
instruções:

```powershell
& "$env:USERPROFILE\.local\bin\claude.exe"
```

**5. Testar.** Aperte `Ctrl+Shift+Alt+F7`: aparece a notificação "🔴 Gravando...". Fale alguma coisa
com um áudio tocando e aperte de novo: aparece "✅ Gravação salva". Alguns minutos depois, o relatório
aparece em `%USERPROFILE%\Transcricoes\Notas`. Para acompanhar o observador:

```powershell
Get-Content "$env:USERPROFILE\Transcricoes\logs\transcritor.log" -Wait -Tail 20
```

Os comandos da tarefa agendada estão em [Comandos do segundo plano](#comandos-do-segundo-plano).

## Uso

### Gravar uma reunião

1. Aperte **`Ctrl+Shift+Alt+F7`** — aparece a notificação **"🔴 Gravando..."**.
2. Faça a reunião normalmente (chamada, vídeo, conversa presencial…).
3. Aperte **`Ctrl+Shift+Alt+F7`** de novo — **"✅ Gravação salva (mm:ss)"**.
4. Em alguns minutos o relatório aparece em `~/Transcricoes/Notas/` (no Windows,
   `%USERPROFILE%\Transcricoes\Notas`).

Use fone de ouvido em chamadas: com caixa de som, o microfone também capta o áudio do computador e a
outra pessoa entra duas vezes na gravação. Por segurança, uma gravação esquecida é encerrada sozinha
após 4 horas.

### Processar um arquivo que você já tem

Copie qualquer áudio ou vídeo para a pasta `Entrada` — o observador processa sozinho.
Formatos aceitos: `.mp3 .wav .m4a .ogg .flac .opus .aac .wma .mp4 .mkv .webm .mov .avi`.

### Onde ficam os resultados

| Pasta (`~/Transcricoes/` ou `%USERPROFILE%\Transcricoes\`) | Conteúdo |
|---|---|
| `Entrada/` | Arquivos aguardando processamento |
| `Brutas/` | Transcrições brutas com falantes (`.txt`) e os dados do relatório (`.json`) |
| `Notas/` | Relatórios em HTML (abra no navegador) |
| `Processados/` | Áudios e vídeos originais já tratados |
| `logs/` | `transcritor.log` (processamento) e `gravacao.log` (gravações) |

### Exemplo de relatório

*Reunião fictícia, gerada a partir de [`exemplos/transcricao-exemplo.txt`](exemplos/transcricao-exemplo.txt).
Abra o [relatório completo](exemplos/relatorio-exemplo.html) no navegador (baixe o arquivo: o GitHub
mostra só o código).*

![Relatório de exemplo: índice lateral, faixa de quem falou quando, resumo executivo e tarefas](docs/img/relatorio-exemplo.png)

O relatório traz:

- **título e resumo executivo** da reunião;
- **quem falou quando**, numa faixa do tempo, com o tempo de fala de cada pessoa (os nomes aparecem
  quando alguém é chamado pelo nome na conversa);
- **tarefas** com responsável e prazo, **pontos técnicos**, **decisões tomadas** e **dúvidas em aberto**;
- **horários clicáveis** em cada item, que levam à fala correspondente na transcrição completa;
- **player do áudio** (o arquivo em `Processados/`), que destaca a fala que está tocando;
- versão para impressão e leitura no celular, sem depender de internet.

### Regerar um relatório sem chamar o Claude

Os dados de cada reunião ficam em `Brutas/<nome>.json`. Para remontar o HTML (por exemplo, depois de
mudar o template), sem gastar o plano do Claude:

```bash
venv/bin/python relatorio.py ~/Transcricoes/Brutas/<nome>.json
```

```powershell
venv\Scripts\python.exe relatorio.py $env:USERPROFILE\Transcricoes\Brutas\<nome>.json
```

### Comandos do segundo plano

| Ação | Linux (serviço systemd) | Windows (tarefa agendada, no PowerShell) |
|---|---|---|
| Ver o estado | `systemctl --user status transcritor` | `Get-ScheduledTask Transcritor \| Get-ScheduledTaskInfo` |
| Acompanhar o log ao vivo | `journalctl --user -u transcritor -f` | `Get-Content "$env:USERPROFILE\Transcricoes\logs\transcritor.log" -Wait -Tail 20` |
| Reiniciar (ex.: depois de atualizar o código) | `systemctl --user restart transcritor` | `Stop-ScheduledTask Transcritor`, espere alguns segundos e `Start-ScheduledTask Transcritor` |
| Parar / iniciar | `systemctl --user stop transcritor` / `start` | `Stop-ScheduledTask Transcritor` / `Start-ScheduledTask Transcritor` |
| Não iniciar mais no login | `systemctl --user disable transcritor` | `Disable-ScheduledTask Transcritor` (volta com `Enable-ScheduledTask`) |

No Windows, a tarefa tenta iniciar a cada minuto: depois de um `Stop-ScheduledTask`, o observador volta
sozinho em até 1 minuto. Para mantê-lo parado, use `Disable-ScheduledTask`.

### Execução manual (sem o segundo plano)

Útil para testar. Pare o serviço (Linux) ou desative a tarefa (Windows) antes de rodar o observador à
mão: o programa recusa uma segunda instância.

Linux:

```bash
venv/bin/python transcricao.py ~/reuniao.mp3        # só transcreve → Brutas/reuniao.txt
venv/bin/python analise.py ~/Transcricoes/Brutas/reuniao.txt   # só gera o relatório
venv/bin/python observador.py                       # observador em primeiro plano (Ctrl+C para sair)
./gravar.sh                                         # liga/desliga a gravação, como o atalho
```

Windows (PowerShell):

```powershell
venv\Scripts\python.exe transcricao.py $env:USERPROFILE\reuniao.mp3   # só transcreve
venv\Scripts\python.exe analise.py $env:USERPROFILE\Transcricoes\Brutas\reuniao.txt   # só gera o relatório
venv\Scripts\python.exe observador.py               # observador em primeiro plano (Ctrl+C para sair)
venv\Scripts\pythonw.exe gravar.py                  # liga/desliga a gravação, como o atalho
```

## Configuração

**`.env`** (criado a partir do [`.env.example`](.env.example); nunca vai para o Git):

| Variável | Padrão | Descrição |
|---|---|---|
| `HF_TOKEN` | — | Token "Read" do Hugging Face (obrigatório para a separação de falantes) |
| `TRANSCRICOES_DIR` | `~/Transcricoes` | Pasta base das cinco pastas de trabalho |
| `HF_HUB_OFFLINE` | `1` | `0` libera a rede para baixar modelos (o `baixar_modelos.py` já faz isso) |
| `CLAUDE_BIN` | `~/.local/bin/claude` (`claude.exe` no Windows) | Caminho do Claude Code |
| `CLAUDE_TIMEOUT` | `900` | Tempo máximo (s) para o Claude gerar os dados de um relatório |

**[`config.py`](config.py)** — modelo (`large-v3`), `compute_type` (`float16`), idioma (`pt`),
`BATCH_SIZE` (reduza para 8 se faltar memória na GPU) e extensões aceitas.

**[`prompt.md`](prompt.md)** — as instruções que o Claude segue para extrair os dados do relatório.
Edite para mudar o tom ou o nível de detalhe; as seções seguem o esquema de [`notas.py`](notas.py).

**[`templates/relatorio.html.j2`](templates/relatorio.html.j2)** — a aparência do relatório. Para ver
uma mudança sem gastar o plano do Claude, regere a partir dos dados já salvos (veja
[Regerar um relatório](#regerar-um-relatório-sem-chamar-o-claude)).

**Gravação** — `GRAVACAO_LIMITE` (segundos, padrão 4 h) encerra uma gravação esquecida. No Linux é
uma variável do [`gravar.sh`](gravar.sh), que também aceita `GRAVACAO_MICROFONE` / `GRAVACAO_SISTEMA`
para testes; no Windows, coloque no `.env`.

## Estrutura do projeto

```text
.
├── observador.py       # segundo plano: observa Entrada, processa um arquivo por vez
├── transcricao.py      # WhisperX: transcrição, alinhamento e separação de falantes
├── analise.py          # pede os dados da reunião ao claude -p e gera o relatório
├── relatorio.py        # monta o relatório HTML a partir dos dados (sem chamar o Claude)
├── notas.py            # formato dos dados (esquema enviado ao Claude) e validação
├── falas.py            # lê a transcrição bruta ([00:01:23] Falante 1: ...)
├── templates/          # modelo do relatório (HTML, CSS e JS embutidos) e a fonte
├── prompt.md           # instruções do relatório para o Claude
├── config.py           # caminhos, modelo, logs e modo offline (escolhe o adaptador do sistema)
├── instancia_unica.py  # trava que impede dois observadores ao mesmo tempo
├── baixar_modelos.py   # baixa/confere os modelos (usado na instalação)
├── gravar.sh           # Linux: liga/desliga a gravação (chamado pelo atalho)
├── install.sh          # Linux: instalador
├── gravar.py           # Windows: liga/desliga a gravação (chamado pelo atalho)
├── gravacao/           # Windows: núcleo da gravação, mistura do áudio e adaptador (WASAPI)
├── install.ps1         # Windows: instalador
├── segundo_plano_windows.ps1   # Windows: registra/remove a tarefa agendada "Transcritor"
├── atalho_windows.ps1  # Windows: cria/remove o atalho Ctrl+Shift+Alt+F7
├── requirements.txt    # dependências com versões fixadas (Linux e Windows)
├── requirements-dev.txt     # pytest
├── requirements-testes.txt  # só o que os testes usam (CI, sem GPU)
├── tests/              # testes automáticos (pytest)
├── exemplos/           # reunião fictícia: transcrição, dados e relatório de exemplo
├── .github/workflows/  # testes no Linux e no Windows a cada envio ao GitHub
├── .env.example        # modelo do arquivo de credenciais
├── CLAUDE.md           # instruções para sessões do Claude Code que desenvolvem o projeto
├── .claude/skills/     # padrões de código seguidos pelo Claude Code no projeto
└── docs/
    ├── PRD.md          # requisitos e tarefas do projeto (versão de trabalho)
    ├── PRD.pdf         # PRD original
    ├── img/            # imagens do README
    ├── plano-relatorio-html.md    # passos do relatório em HTML (T13 a T17)
    └── plano-multiplataforma.md   # passos do suporte a Windows (T18 a T24)
```

## Decisões técnicas

- **Gravação à prova de corrida** — o ffmpeg grava em blocos e pode passar 10 s sem o arquivo
  crescer. Por isso a gravação usa um nome oculto (`Entrada/.reuniao_….mp3`, ignorado pelo observador)
  e só é renomeada, de forma atômica, quando termina. Um processo "guardião" finaliza a gravação
  também quando bate o limite de duração ou quando o ffmpeg cai.
- **Dispositivos dinâmicos** — no Linux, `-f pulse -i default` e `@DEFAULT_MONITOR@`; no Windows, o
  microfone padrão e o loopback WASAPI da saída padrão. Os dois seguem o microfone e a saída de áudio
  atuais; nada de nomes fixos de placa de som.
- **Detecção por eventos** — `watchdog` (inotify no Linux, `ReadDirectoryChangesW` no Windows) em vez
  de varredura periódica, com fila de um único
  processador e espera até o tamanho do arquivo parar de mudar.
- **GPU sob controle** — cada modelo é carregado, usado e liberado antes do próximo, mesmo em caso de
  erro (`try/finally`).
- **`claude -p` isolado** — sem nenhuma ferramenta (`--tools ""`), sem conectores MCP, sem gravar a
  sessão em disco, executado fora do repositório (para não carregar o `CLAUDE.md` do projeto), com a
  transcrição via stdin (argumentos no Linux são limitados a 128 KB) e timeout. O conteúdo da
  transcrição é tratado só como dado, nunca como instrução.
- **Relatório autocontido** — um único arquivo HTML, com CSS, JavaScript e fonte embutidos e uma
  política de segurança (CSP) que bloqueia qualquer acesso externo: abre sem internet e não vaza nada.
  O player só aponta para o áudio em `Processados/`, sem embuti-lo.
- **Dados antes do HTML** — o Claude devolve dados validados por um esquema (`--json-schema`), não
  texto livre; horários que não batem com nenhuma fala são descartados. Assim a aparência muda sem
  chamar o Claude de novo.
- **Falhas sem perda** — o relatório só é gravado inteiro (arquivo temporário + rename); o áudio só sai
  de `Entrada/` depois do sucesso; transcrição e dados prontos são reaproveitados se uma etapa
  seguinte falhar.
- **Instância única** — trava com `filelock` (nos dois sistemas), liberada automaticamente se o processo morrer.
- **Log limpo** — formato único, com cor só no terminal; bibliotecas mostram apenas avisos e erros.

## Testes

Os testes não usam GPU nem chamam o Claude:

```bash
venv/bin/pip install -r requirements-dev.txt && venv/bin/pytest
```

```powershell
venv\Scripts\python.exe -m pip install -r requirements-dev.txt; venv\Scripts\python.exe -m pytest
```

Eles também rodam a cada envio ao GitHub, no Linux e no Windows.

## Desempenho

Medido numa RTX 3060 (12 GB), com os modelos em cache:

| Medida | Valor |
|---|---|
| Áudio de 40 s, do arquivo na `Entrada` até o relatório pronto | ~35 s (transcrição ~20 s, relatório ~8 s) |
| VRAM durante a transcrição (`large-v3`, float16) | ~4,8 GB |
| Download inicial (dependências + modelos) | alguns GB de pacotes + ~5 GB de modelos |

Boa parte do tempo de um arquivo curto é o carregamento dos modelos; em reuniões longas o tempo
cresce com a duração do áudio.

## Solução de problemas

<details>
<summary><b>O atalho não faz nada</b></summary>

**Linux:** confira se o atalho aparece em *Configurações → Teclado → Atalhos → Atalhos
personalizados*. Rode `./gravar.sh` no terminal para ver se a gravação inicia, e consulte
`~/Transcricoes/logs/gravacao.log`.

**Windows:** confira se existe *Menu Iniciar → Transcritor → Gravar reunião* (se não, rode
`powershell -ExecutionPolicy Bypass -File atalho_windows.ps1`). Rode `venv\Scripts\pythonw.exe gravar.py`
para testar, e consulte `%USERPROFILE%\Transcricoes\logs\gravacao.log`.
</details>

<details>
<summary><b>A gravação não tem o áudio do sistema</b></summary>

A gravação capta a saída de áudio que é a padrão no momento em que ela começa. Confira em
*Configurações → Som* qual saída está ativa. Se você trocar de saída durante a gravação (por exemplo,
conectar um fone Bluetooth), o áudio do sistema pode deixar de ser captado: pare e inicie de novo.
</details>

<details>
<summary><b>"Já existe um observador rodando"</b></summary>

O segundo plano já está ativo. Para rodar o observador à mão, pare antes: no Linux,
`systemctl --user stop transcritor`; no Windows, `Disable-ScheduledTask Transcritor` e
`Stop-ScheduledTask Transcritor` (depois, `Enable-ScheduledTask Transcritor`).
</details>

<details>
<summary><b>Erro de modelo não encontrado / LocalEntryNotFoundError</b></summary>

A transcrição roda offline e não baixa modelos sozinha. Se o cache (`~/.cache/huggingface`, no
Windows `%USERPROFILE%\.cache\huggingface`) foi apagado, baixe de novo com
`venv/bin/python baixar_modelos.py` (Windows: `venv\Scripts\python.exe baixar_modelos.py`).
</details>

<details>
<summary><b>Erro 401/403 ou "gated repo" na separação de falantes</b></summary>

Aceite os termos em <https://huggingface.co/pyannote/speaker-diarization-community-1>, logado na mesma
conta do token, e confira o `HF_TOKEN` no `.env`.
</details>

<details>
<summary><b>CUDA indisponível</b></summary>

Verifique o driver com `nvidia-smi`. Depois:
`venv/bin/python -c "import torch; print(torch.cuda.is_available())"` (Windows:
`venv\Scripts\python.exe -c ...`) deve imprimir `True`.
</details>

<details>
<summary><b>A transcrição saiu, mas o relatório não</b></summary>

Veja o motivo no log (`journalctl --user -u transcritor -n 50` no Linux; `logs\transcritor.log` no
Windows). Causas comuns: Claude Code sem login (rode `claude` uma vez) ou limite do plano atingido. O
áudio fica em `Entrada/` e a transcrição em `Brutas/`; ao reiniciar o observador (veja
[Comandos do segundo plano](#comandos-do-segundo-plano)), o relatório é gerado reaproveitando a transcrição.
</details>

<details>
<summary><b>Windows: <code>WinError 126</code> ao carregar <code>c10.dll</code> ou <code>ctranslate2.dll</code></b></summary>

Falta o Microsoft Visual C++ Redistributable (x64). Instale com
`winget install Microsoft.VCRedist.2015+.x64` (pede permissão de administrador).
</details>

<details>
<summary><b>Windows: <code>WinError 1314</code> ao baixar os modelos</b></summary>

O Hugging Face precisa criar links simbólicos no cache. Ligue o *Modo de Desenvolvedor* em
*Configurações → Sistema → Para desenvolvedores* e rode a instalação de novo. Ele pode ser desligado
depois do download: a transcrição roda sem rede e não precisa dele.
</details>

<details>
<summary><b>Windows: o pip falha com <code>No such file or directory</code></b></summary>

O caminho do projeto é longo demais: o Windows limita caminhos a 260 caracteres e alguns arquivos do
PyTorch ficam muito fundos dentro do `venv`. Clone o projeto numa pasta curta, como
`%USERPROFILE%\ia-transcription-tools` (o `install.ps1` confere isso antes de instalar).
</details>

<details>
<summary><b>Windows: <code>python</code> abre a Microsoft Store</b></summary>

É o atalho da Store, que aparece quando o Python não está instalado ou não está no PATH. Instale com
`winget install Python.Python.3.12` e desligue o atalho em *Configurações → Aplicativos →
Configurações avançadas → Aliases de execução*.
</details>

<details>
<summary><b>Windows: aviso <code>torchcodec is not installed correctly</code> no log</b></summary>

É inofensivo. O `torchcodec` não acha as bibliotecas compartilhadas do FFmpeg (o do winget vem num
arquivo só), mas o áudio chega ao pyannote já carregado em memória, sem passar por ele.
</details>

<details>
<summary><b>Windows: a transcrição está muito mais lenta que o esperado</b></summary>

Confira se a tarefa foi registrada pelo `segundo_plano_windows.ps1` (ou pelo `install.ps1`): ele usa
prioridade normal. Tarefas criadas à mão no Agendador ficam com prioridade baixa, o que deixa a
transcrição cerca de 4 vezes mais lenta. Rode o script de novo para corrigir.
</details>

## Limitações

- A separação de falantes erra com falas sobrepostas ou vozes parecidas, e os falantes não têm nome
  ("Falante 1", "Falante 2"…), a menos que alguém seja chamado pelo nome na conversa.
- Termos técnicos podem sair errados na transcrição; o Claude corrige quando o contexto deixa claro.
- Cada relatório consome um pouco do limite do seu plano do Claude.
- Exige GPU NVIDIA. Roda no Linux e no Windows; o macOS não é suportado.
- No Linux, a gravação ainda usa o `gravar.sh`; o `gravar.py` (o mesmo do Windows) ganha um adaptador
  para Linux numa próxima etapa.

## Roadmap

- [ ] Renomear falantes automaticamente pelo contexto da conversa
- [ ] Enviar relatórios para Notion, Obsidian ou Google Drive
- [x] Suporte a Windows, separando o núcleo (Python) dos adaptadores de cada sistema (gravação,
  atalho, segundo plano e instalação) — veja o [plano](docs/plano-multiplataforma.md)
- [ ] Gravação do Linux pelo `gravar.py`, no lugar do `gravar.sh`
- [ ] Suporte a macOS, com novos adaptadores sobre o mesmo núcleo

## Desinstalação

**Linux:**

```bash
systemctl --user disable --now transcritor
rm ~/.config/systemd/user/transcritor.service && systemctl --user daemon-reload
# Atalho: remova em Configurações → Teclado → Atalhos → Atalhos personalizados
rm -rf venv                              # ambiente Python (~7,6 GB)
rm -rf ~/.cache/huggingface/hub/models--Systran--faster-whisper-large-v3 \
       ~/.cache/huggingface/hub/models--jonatasgrosman--wav2vec2-large-xlsr-53-portuguese \
       ~/.cache/huggingface/hub/models--pyannote--speaker-diarization-community-1   # modelos (~5,3 GB)
```

**Windows** (PowerShell, na pasta do projeto):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File segundo_plano_windows.ps1 -Remover   # tarefa agendada
powershell -NoProfile -ExecutionPolicy Bypass -File atalho_windows.ps1 -Remover          # atalho
Remove-Item -Recurse -Force venv                                                          # ambiente Python
$Cache = "$env:USERPROFILE\.cache\huggingface\hub"                                        # modelos (~5,3 GB)
Remove-Item -Recurse -Force "$Cache\models--Systran--faster-whisper-large-v3",
    "$Cache\models--jonatasgrosman--wav2vec2-large-xlsr-53-portuguese",
    "$Cache\models--pyannote--speaker-diarization-community-1"
```

A pasta `Transcricoes`, com as suas gravações e relatórios, não é apagada.

## Licença e créditos

Distribuído sob a licença MIT — veja [`LICENSE`](LICENSE).

Construído sobre projetos abertos excelentes:
[WhisperX](https://github.com/m-bain/whisperX),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) /
[OpenAI Whisper](https://github.com/openai/whisper),
[pyannote.audio](https://github.com/pyannote/pyannote-audio),
[wav2vec2 em português](https://huggingface.co/jonatasgrosman/wav2vec2-large-xlsr-53-portuguese)
e [watchdog](https://github.com/gorakhargosh/watchdog). Os relatórios são gerados com o
[Claude Code](https://claude.com/claude-code), da Anthropic.

O projeto foi desenvolvido tarefa a tarefa a partir do [PRD](docs/PRD.md), com o Claude Code como par
de programação.
