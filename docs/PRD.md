# PRD – Transcritor Automático de Reuniões (Linux e Windows)

> Versão de trabalho em Markdown, convertida de `docs/PRD.pdf` (o original, que cobre só o Linux).
> O status das tarefas (ex.: `T1 ✅`) é marcado **neste arquivo**.
> O suporte a Windows (T18 a T24) foi acrescentado depois do PDF, na branch `feat/multiplataforma`;
> os passos estão em `docs/plano-multiplataforma.md`. Falta só a gravação do Linux pelo `gravar.py`
> (tarefas 10 a 12 da T20), que precisa de uma máquina Linux.

## 1. Visão geral

Ferramenta pessoal para Linux (Mint/Ubuntu) e Windows que grava reuniões em áudio, transcreve automaticamente com WhisperX (com separação de falantes) e usa o Claude Code em modo não interativo (`claude -p`) para gerar um relatório organizado em HTML. O usuário só aperta um atalho para começar e parar a gravação; todo o resto acontece sozinho.

O mesmo código roda nos dois sistemas: um **núcleo** em Python (observar a pasta, transcrever, chamar o
Claude, gerar o relatório) e **adaptadores por sistema** só onde o sistema muda de verdade (captura de
áudio, aviso na tela, atalho de teclado, execução em segundo plano e instalação).

## 2. Objetivos

- Eliminar o trabalho manual de transcrever e resumir reuniões.
- Gerar um relatório com resumo, decisões, tarefas, pontos técnicos e dúvidas em aberto.
- Funcionar em segundo plano, iniciando no login, sem intervenção.
- Projeto versionado no GitHub, sem expor dados sensíveis.

## 3. Fora do escopo (por enquanto)

- Suporte a macOS.
- Transcrição em tempo real.
- Gravação de tela/vídeo pela ferramenta (vídeos podem ser jogados na pasta manualmente).
- Controle de duplicatas por hash.
- Interface gráfica.

## 4. Fluxo do usuário

1. Usuário aperta o atalho de teclado → começa a gravação (microfone + áudio do sistema).
2. Usuário aperta o atalho de novo → gravação para e o MP3 é salvo em `~/Transcricoes/Entrada`.
3. O serviço detecta o arquivo novo (via watchdog, por eventos do sistema de arquivos, sem polling).
4. WhisperX transcreve em português, com diarização.
5. Transcrição bruta é salva em `~/Transcricoes/Brutas`.
6. Script chama `claude -p` com a transcrição e um prompt fixo.
7. O Claude devolve os dados da reunião (JSON, guardado em `Brutas`) e o relatório em HTML é salvo em
   `~/Transcricoes/Notas`.
8. Arquivo original é movido para `~/Transcricoes/Processados`.

## 5. Requisitos técnicos

- **SO:** Linux Mint/Ubuntu (PipeWire/PulseAudio) ou Windows 10/11.
- **GPU:** NVIDIA (8–12 GB VRAM), driver instalado (o PyTorch traz o próprio runtime CUDA).
- **Linguagem:** Python 3.10+.
- **Bibliotecas:** watchdog, whisperx (PyTorch com CUDA), python-dotenv, filelock.
- **Modelo:** WhisperX `large-v3`, `compute_type=float16`, idioma `pt`.
- **Diarização:** pyannote via token gratuito do Hugging Face (guardado em `.env`).
- **Gravação:** MP3 com microfone padrão + saída de áudio padrão. Linux: ffmpeg com PulseAudio.
  Windows: captura WASAPI (microfone + loopback da saída) e ffmpeg para o MP3.
- **IA:** Claude Code instalado e logado (usa o plano do usuário).
- **Execução:** em segundo plano, iniciando no login, com reinício automático. Linux: serviço de
  usuário do systemd. Windows: tarefa do Agendador de Tarefas ao fazer logon.
- **Atalho:** `Ctrl+Shift+Alt+F7`. Linux: atalho personalizado do Cinnamon. Windows: atalho `.lnk`
  com tecla de atalho.

## 6. Estrutura de pastas

`~` é a pasta do usuário: `/home/<usuário>` no Linux e `C:\Users\<usuário>` no Windows.

- `~/Transcricoes/Entrada` – arquivos aguardando processamento
- `~/Transcricoes/Brutas` – transcrições brutas (`.txt`) e dados do relatório (`.json`)
- `~/Transcricoes/Notas` – relatórios em HTML
- `~/Transcricoes/Processados` – arquivos originais já tratados
- `~/Transcricoes/logs` – logs do serviço

## 7. Formato do relatório gerado

Nome: `AAAA-MM-DD_HHMM_nome-do-arquivo.html`, um arquivo único que abre sem internet. Seções: Resumo executivo; Tarefas (com responsáveis e prazos, quando identificáveis); Pontos técnicos; Decisões tomadas; Dúvidas em aberto; e a transcrição completa com player do áudio. Cada item aponta para o momento da conversa, e uma faixa mostra quem falou quando. O Claude também deve corrigir termos técnicos mal transcritos. Exemplo em `exemplos/relatorio-exemplo.html`.
*Até a T12 a saída era uma nota em Markdown (`.md`); as tarefas T13 a T17 a trocaram pelo relatório em HTML.*

## 8. Tarefas

São 24 tarefas, cada uma pode ser entregue inteira ao Claude Code. Cada uma tem um critério de pronto.
As tarefas T13 a T17 trocam a nota em Markdown pelo relatório em HTML: o desenho está em
`docs/alteracao-relatorio-html.md` e os passos em `docs/plano-relatorio-html.md`.
As tarefas T18 a T24 levam o projeto ao Windows sem perder o Linux: os passos atômicos (um commit cada)
estão em `docs/plano-multiplataforma.md`. A T17 não depende delas e pode ser feita antes ou depois.

### T1 ✅ — Preparar o sistema

Rodar `nvidia-smi` para anotar placa, VRAM e versão do CUDA. Instalar `ffmpeg`, `python3-venv` e `git` via apt.
**Pronto quando:** `nvidia-smi` e `ffmpeg -version` funcionam.

### T2 ✅ — Criar o repositório

Criar a pasta do projeto, `git init`, repositório no GitHub e `.gitignore` ignorando `.env`, `venv/`, áudios, transcrições, notas e logs.
**Pronto quando:** primeiro commit enviado e `git status` não mostra esses arquivos.

### T3 ✅ — Ambiente Python com GPU

Criar o venv, instalar PyTorch com CUDA compatível, WhisperX, watchdog e python-dotenv; gerar `requirements.txt`.
**Pronto quando:** `torch.cuda.is_available()` retorna `True` e `import whisperx` funciona.

### T4 ✅ — Credenciais e Claude

Criar token do Hugging Face, aceitar os termos dos modelos pyannote, salvar no `.env` (com `.env.example` sem valor). Confirmar que `claude -p "diga olá"` responde.
**Pronto quando:** os dois funcionam e o `.env` está fora do Git.

### T5 ✅ — Configuração, pastas e logs

Criar `config.py` com caminhos, modelo `large-v3`, float16, idioma pt e extensões aceitas. Criar as cinco pastas automaticamente e logs em `~/Transcricoes/logs`.
**Pronto quando:** rodar duas vezes sem erro e o log registrar mensagens.

### T6 ✅ — Módulo de transcrição

Transcrever com WhisperX, alinhar palavras, separar falantes, formatar como `[00:01:23] Falante 1: ...`, salvar em `Brutas` e liberar a memória da GPU ao final.
**Pronto quando:** um áudio de teste vira um `.txt` legível com falantes marcados.

### T7 ✅ — Módulo de análise com o Claude

Criar `prompt.md` com as seções da nota, chamar `claude -p` via subprocess com timeout e `--allowedTools` mínimo, salvar a nota em `Notas` como `AAAA-MM-DD_HHMM_nome.md` e, se falhar, registrar no log mantendo a transcrição bruta.
**Pronto quando:** uma transcrição de teste vira uma nota completa.

### T8 ✅ — Observador da pasta

Usar watchdog em `Entrada`, filtrar formatos, esperar a cópia terminar, processar um arquivo por vez, tratar pendentes ao iniciar e mover para `Processados` após sucesso.
**Pronto quando:** jogar um MP3 na pasta gera a nota sozinho e o arquivo não é reprocessado.

### T9 ✅ — Gravação com atalho

Identificar microfone e monitor com `pactl list short sources`, gravar os dois misturados em MP3 com ffmpeg num arquivo temporário, script bash que inicia/para (via PID), avisa com `notify-send` e move o MP3 para `Entrada` ao parar. Configurar o atalho no Mint.
**Pronto quando:** o atalho inicia e para, e a gravação tem as duas vozes.

### T10 ✅ — Serviço systemd

Criar `~/.config/systemd/user/transcritor.service` com o Python do venv e `Restart=on-failure`, ativar com `systemctl --user enable --now transcritor`.
**Pronto quando:** o serviço sobe após reiniciar o computador e volta sozinho se for encerrado.

### T11 ✅ — README e instalador

README com instalação, token, atalho e comandos do serviço (status, parar, reiniciar, `journalctl --user -u transcritor`), mais um `install.sh` que faz tudo.
**Pronto quando:** uma instalação limpa funciona seguindo só o README.

### T12 ✅ — Teste final e publicação

Gravar uma reunião real de alguns minutos, conferir a nota, adicionar licença MIT, revisar segredos e fazer push.
**Pronto quando:** tudo funciona de ponta a ponta e o repositório está publicado sem `.env` nem áudios.

### T13 ✅ — Dados estruturados do Claude

Novo prompt com saída em dados (JSON validado por `--json-schema`), validação de horários e participantes e gravação em `Brutas/<nome>.json`.
**Pronto quando:** uma transcrição de teste gera um JSON válido, com todas as seções, e todos os horários apontam para falas que existem.

### T14 ✅ — Template HTML e renderização

Template da Opção B (`templates/relatorio.html.j2`) com fonte embutida, `relatorio.py` (duração, barra de falantes, marcas de tempo), regras para dados grandes, modo escuro e impressão.
**Pronto quando:** os dados de exemplo e um conjunto exagerado geram HTML que não referencia nada externo, não tem rolagem horizontal em 375 px nem em 1280 px, imprime bem e tem o visual aprovado pelo usuário.

### T15 ✅ — Integração no fluxo automático

`analise.py` gera o `.html` no lugar do `.md`, o observador passa o áudio (duração) e os dados são reaproveitados em nova tentativa.
**Pronto quando:** jogar um MP3 em `Entrada` gera o `.html` em `Notas` sozinho; uma falha do Claude mantém a transcrição e é refeita no próximo início.

### T16 ✅ — Player de áudio no relatório

Player abaixo de "Transcrição completa" que toca o áudio guardado em `Processados` (o HTML só aponta para o arquivo, sem embuti-lo), destacando a fala que está tocando; clicar num horário posiciona o áudio naquele ponto. Se o áudio não estiver mais lá, o relatório avisa e continua funcionando.
**Pronto quando:** um áudio processado pelo serviço gera um relatório cujo player toca o arquivo de `Processados` no Chrome e no Firefox, destaca a fala atual e mostra o aviso quando o áudio é removido.

### T17 ✅ — Exemplo e documentação

Relatório de exemplo com reunião fictícia em `exemplos/`, print no README, PRD e `CLAUDE.md` atualizados.
**Pronto quando:** o README mostra o relatório de exemplo e nenhum dado real foi versionado.
*Concluída: reunião fictícia em `exemplos/` (transcrição, dados e relatório), print em
`docs/img/relatorio-exemplo.png` no README, e README, PRD, `CLAUDE.md` e `install.sh` trocados de nota
em Markdown para relatório em HTML.*

### T18 ✅ — Dependências e ambiente no Windows

Instalar Python, ffmpeg e Claude Code no Windows; deixar o `requirements.txt` válido nos dois sistemas
(pacotes só de Linux marcados com `sys_platform`, PyTorch com CUDA vindo do índice do PyTorch);
registrar o ambiente Windows no `CLAUDE.md`.
**Pronto quando:** no Windows, `torch.cuda.is_available()` retorna `True` e `import whisperx` funciona;
no Linux, a instalação resolve as mesmas versões de antes.
*Concluída no Windows. A parte do Linux foi simulada com `uv pip compile --python-platform` e ainda
precisa ser conferida num Linux real (detalhes em `docs/plano-multiplataforma.md`, tarefa 2).*

### T19 ✅ — Núcleo portátil

Trocar a trava `fcntl` por `filelock`, usar UTF-8 explícito na chamada ao `claude -p`, escolher o
caminho padrão do Claude Code por sistema e encerrar o observador corretamente no Windows.
**Pronto quando:** os testes passam nos dois sistemas e um áudio jogado em `Entrada` no Windows gera o
relatório HTML sozinho.
*Concluída no Windows (testes e ponta a ponta). No Linux, os testes passam no CI da T24.*

### T20 — Gravação modular (Linux)

Trocar o `gravar.sh` por `gravar.py`: a lógica comum (liga/desliga, nome oculto, renomear ao parar,
recuperar órfãs, limite de duração) escrita uma vez, e um adaptador do Linux para captura (ffmpeg com
PulseAudio) e aviso (`notify-send`).
**Pronto quando:** no Linux, o atalho inicia e para pelo `gravar.py`, a gravação tem as duas vozes e os
testes da T9 continuam passando.

### T21 ✅ — Gravação no Windows

Adaptador do Windows: microfone padrão + loopback da saída padrão (WASAPI), MP3 com nome oculto, parada
pela segunda chamada do atalho, notificação do Windows e atalho `.lnk` com `Ctrl+Shift+Alt+F7`.
**Pronto quando:** no Windows, o atalho inicia e para, e a gravação tem as duas vozes.
*Concluída no Windows (atalho real → gravação → relatório). O `gravar.py` e o núcleo comum vieram
para cá; o adaptador do Linux segue pendente na T20.*

### T22 ✅ — Segundo plano no Windows

Registrar o observador como tarefa do Agendador de Tarefas ao fazer logon, com reinício em caso de
falha, rodando o Python do venv sem janela.
**Pronto quando:** o observador sobe após reiniciar o computador e volta sozinho se for encerrado.
*Concluída: tarefa `Transcritor` (`segundo_plano_windows.ps1`), que subiu após o reinício e voltou em
menos de 1 minuto depois de encerrada à força. Roda com prioridade normal (a padrão do Agendador deixava
a transcrição cerca de 4 vezes mais lenta).*

### T23 ✅ — Instalador do Windows

`install.ps1` idempotente com as mesmas etapas e opções do `install.sh`.
**Pronto quando:** uma instalação limpa no Windows funciona seguindo só o README.
*Concluída: `install.ps1` instalou do zero numa cópia limpa (~7 min) seguindo só o README; rodado de
novo, só confere o que já existe (~9 s). Na instalação real, atualizou a tarefa `Transcritor` e o atalho.*

### T24 ✅ — Documentação e testes nos dois sistemas

README com instalação e uso no Linux e no Windows; testes automáticos (GitHub Actions) nos dois
sistemas; PR da branch `feat/multiplataforma` para `main`.
**Pronto quando:** os testes automáticos passam nos dois sistemas e o README cobre os dois.
*Concluída: o README cobre os dois sistemas e o CI (`.github/workflows/testes.yml`) passou no
`ubuntu-latest` e no `windows-latest`, além de conferir que o `requirements.txt` completo resolve no
Linux. O PR para `main` é aberto quando o usuário pedir.*

## 9. Riscos e limitações

- Diarização erra com falas sobrepostas ou vozes parecidas; falantes não têm nome.
- Termos técnicos podem sair errados (mitigado pelo Claude).
- Conflitos de versão entre PyTorch, CUDA e WhisperX na instalação.
- Cada relatório consome do limite do plano do Claude.
- Gravações contêm dados sensíveis: nunca versionar.
- Dois sistemas para manter: uma mudança pode funcionar num e quebrar no outro (mitigado por testes
  automáticos nos dois e por manter as diferenças só nos adaptadores).
- Captura do áudio do sistema no Windows depende do loopback WASAPI; dispositivos que não o oferecem
  ficam sem o áudio do sistema.

## 10. Ideias futuras

- Renomear falantes automaticamente pelo contexto.
- Enviar notas para Notion, Obsidian ou Google Drive.
- Suporte a macOS, com um novo conjunto de adaptadores sobre o mesmo núcleo.
