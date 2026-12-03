# Instalador do Transcritor Automático de Reuniões no Windows (GPU NVIDIA). Equivale ao install.sh.
# Pode ser executado quantas vezes quiser: só faz o que ainda falta.
#
# Uso:  powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 [opções]
#   -Sim          responde "sim" a todas as perguntas (não pede o token)
#   -SemModelos   não baixa os modelos agora (depois: venv\Scripts\python.exe baixar_modelos.py)
#   -SemServico   não registra a tarefa agendada do observador (segundo plano)
#   -SemAtalho    não cria o atalho de teclado da gravação
#
# Nunca roda nada que peça administrador: o que exige elevação (Python, ffmpeg, Visual C++) é
# indicado com o comando winget exato, para você executar.
# Salvo em UTF-8 com BOM: sem ele, o PowerShell 5.1 lê os acentos como cp1252.

param(
    [switch]$Sim,
    [switch]$SemModelos,
    [switch]$SemServico,
    [switch]$SemAtalho
)

$ErrorActionPreference = "Stop"

$Projeto = $PSScriptRoot
$Venv = Join-Path $Projeto "venv"
$Python = Join-Path $Venv "Scripts\python.exe"
$ArquivoEnv = Join-Path $Projeto ".env"
$PastaDoClaude = Join-Path $env:USERPROFILE ".local\bin"
$Claude = Join-Path $PastaDoClaude "claude.exe"
$LoginDoClaude = Join-Path $env:USERPROFILE ".claude\.credentials.json"
$Tecla = "Ctrl+Shift+Alt+F7"
$UrlDoToken = "https://huggingface.co/settings/tokens"
$UrlDosTermos = "https://huggingface.co/pyannote/speaker-diarization-community-1"
$VersoesDoPython = @("3.12", "3.13", "3.11", "3.10")  # as que o WhisperX aceita, a testada primeiro
$TamanhoMaximoDoProjeto = 100  # caracteres, para caber o venv no limite de 260 do Windows
$FormatoDoToken ="^hf_[A-Za-z0-9]+$"
$LinhaDoToken = "(?m)^HF_TOKEN=([^\r\n]*)"
$Pendencias = New-Object System.Collections.Generic.List[string]

function Write-Passo([string]$Texto) { Write-Host ""; Write-Host "==> $Texto" -ForegroundColor Cyan }
function Write-Ok([string]$Texto) { Write-Host "  [ok] $Texto" -ForegroundColor Green }
function Write-Aviso([string]$Texto) { Write-Host "  [!] $Texto" -ForegroundColor Yellow }
function Write-Erro([string]$Texto) { Write-Host "  [x] $Texto" -ForegroundColor Red }

function Stop-Instalacao([string]$Motivo) {
    Write-Erro $Motivo
    exit 1
}

function Confirm-Pergunta([string]$Pergunta) {
    # Pergunta sim/não (padrão: sim). Com -Sim, responde sim sem perguntar.
    if ($Sim) { return $true }
    $Resposta = Read-Host "  $Pergunta [S/n]"
    return ($Resposta -eq "" -or $Resposta -match "^[sSyY]")
}

function Test-ComandoFunciona([scriptblock]$Comando) {
    # Roda um programa sem mostrar nada; no PowerShell 5.1, esconder os erros dele com Stop quebraria.
    $ErrorActionPreference = "Continue"
    & $Comando *> $null
    return $LASTEXITCODE -eq 0
}

function Assert-ComandoDeuCerto([string]$Motivo) {
    if ($LASTEXITCODE -ne 0) { Stop-Instalacao $Motivo }
}

function Test-ProgramaNoPath([string]$Programa) {
    return [bool](Get-Command $Programa -ErrorAction SilentlyContinue)
}

# --- 1. Sistema --------------------------------------------------------------------------------

function Assert-Gpu {
    $TemGpu = (Test-ProgramaNoPath "nvidia-smi") -and (Test-ComandoFunciona { nvidia-smi })
    if (-not $TemGpu) {
        Stop-Instalacao "GPU NVIDIA não encontrada (nvidia-smi falhou). Instale o driver da NVIDIA e tente de novo."
    }
    Write-Ok "GPU: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | Select-Object -First 1)"
}

function Test-CaminhosLongosLiberados {
    $Chave = "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem"
    return (Get-ItemProperty $Chave -ErrorAction SilentlyContinue).LongPathsEnabled -eq 1
}

function Assert-CaminhoDoProjetoCurto {
    # Sem caminhos longos liberados, o Windows limita cada caminho a 260 caracteres, e o arquivo mais
    # fundo do torch tem ~140 dentro do venv: o pip falha com "No such file or directory".
    $CaminhoCurto = $Projeto.Length -le $TamanhoMaximoDoProjeto
    if ($CaminhoCurto -or (Test-CaminhosLongosLiberados)) { return }
    Write-Aviso "A pasta do projeto tem $($Projeto.Length) caracteres (limite: $TamanhoMaximoDoProjeto sem caminhos longos)."
    Write-Aviso "Mova o projeto para uma pasta mais curta, ou libere caminhos longos (PowerShell como administrador):"
    Write-Host "      New-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force"
    Stop-Instalacao "Caminho do projeto longo demais para instalar o PyTorch."
}

function Test-VisualCppInstalado {
    # Sem ele, "import torch" falha com WinError 126 (c10.dll).
    $Chave = "HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
    return (Get-ItemProperty $Chave -ErrorAction SilentlyContinue).Installed -eq 1
}

function Find-VersaoDoPython {
    # Primeira versão aceita que o lançador "py" encontra; vazio se nenhuma.
    return $VersoesDoPython | Where-Object { Test-PythonDisponivel $_ } | Select-Object -First 1
}

function Test-PythonDisponivel([string]$Versao) {
    return (Test-ProgramaNoPath "py") -and (Test-ComandoFunciona { py "-$Versao" -c "pass" })
}

function Test-FaltaPython {
    # O Python do sistema só importa enquanto o venv ainda não existe.
    return -not (Test-Path -LiteralPath $Python) -and -not (Find-VersaoDoPython)
}

$ProgramasDoSistema = @(
    @{ Instalar = "winget install Python.Python.3.12"; Falta = { Test-FaltaPython } },
    @{ Instalar = "winget install Gyan.FFmpeg"; Falta = { -not (Test-ProgramaNoPath "ffmpeg") } },
    @{ Instalar = "winget install Microsoft.VCRedist.2015+.x64"; Falta = { -not (Test-VisualCppInstalado) } }
)

function Get-ProgramasQueFaltam {
    # Comando winget de cada programa ausente.
    return $ProgramasDoSistema | Where-Object { & $_.Falta } | ForEach-Object { $_.Instalar }
}

function Assert-ProgramasDoSistema {
    $Faltam = @(Get-ProgramasQueFaltam)
    if ($Faltam.Count -gt 0) {
        Write-Aviso "Faltam programas. Rode cada comando abaixo (alguns pedem administrador):"
        $Faltam | ForEach-Object { Write-Host "      $_" }
        Stop-Instalacao "Depois, abra um PowerShell novo (para atualizar o PATH) e rode o instalador de novo."
    }
    Write-Ok "Programas do sistema: Python, ffmpeg e Visual C++ Redistributable"
}

function Test-Sistema {
    Write-Passo "1/8 Verificando o sistema"
    Assert-Gpu
    Assert-CaminhoDoProjetoCurto
    Assert-ProgramasDoSistema
}

# --- 2. Ambiente Python ------------------------------------------------------------------------

function New-Venv {
    if (Test-Path -LiteralPath $Python) { return }
    $Versao = Find-VersaoDoPython
    py "-$Versao" -m venv $Venv
    Assert-ComandoDeuCerto "Não foi possível criar o venv com o Python $Versao."
    Write-Ok "venv criado com o Python $Versao em $Venv"
}

function Install-Dependencias {
    & $Python -m pip install --quiet --upgrade pip
    Assert-ComandoDeuCerto "Falha ao atualizar o pip."
    & $Python -m pip install --quiet --progress-bar off -r (Join-Path $Projeto "requirements.txt")
    Assert-ComandoDeuCerto "Falha ao instalar as dependências (veja as mensagens acima)."
}

function Assert-TorchEnxergaAGpu {
    $EnxergaAGpu = Test-ComandoFunciona { & $Python -c "import torch, whisperx; assert torch.cuda.is_available()" }
    if (-not $EnxergaAGpu) {
        Stop-Instalacao "As dependências instalaram, mas o PyTorch não enxerga a GPU (torch.cuda.is_available() = False)."
    }
    Write-Ok "Dependências instaladas; PyTorch enxerga a GPU"
}

function Install-AmbientePython {
    Write-Passo "2/8 Ambiente Python (venv + dependências; a primeira vez baixa alguns GB)"
    New-Venv
    Install-Dependencias
    Assert-TorchEnxergaAGpu
}

# --- 3. Token do Hugging Face ------------------------------------------------------------------

function New-ArquivoEnv {
    if (Test-Path -LiteralPath $ArquivoEnv) { return }
    Copy-Item -LiteralPath (Join-Path $Projeto ".env.example") -Destination $ArquivoEnv
    Write-Ok ".env criado a partir do .env.example"
}

function Get-TokenDoEnv {
    $Encontrado = [regex]::Match([IO.File]::ReadAllText($ArquivoEnv), $LinhaDoToken)
    return $Encontrado.Groups[1].Value.Trim()
}

function Test-PodePerguntar {
    return (-not $Sim) -and (-not [Console]::IsInputRedirected)
}

function Read-TokenEscondido {
    # O que é digitado não aparece na tela; vazio com -Sim ou sem alguém no teclado.
    if (-not (Test-PodePerguntar)) { return "" }
    $Escondido = Read-Host "  Cole o token (Enter para pular)" -AsSecureString
    $Credencial = New-Object System.Management.Automation.PSCredential("token", $Escondido)
    return $Credencial.GetNetworkCredential().Password.Trim()
}

function Save-Token([string]$Token) {
    # Gravado pelo próprio PowerShell: o token não aparece na linha de comando de nenhum processo.
    $Texto = [regex]::Replace([IO.File]::ReadAllText($ArquivoEnv), $LinhaDoToken, "HF_TOKEN=$Token")
    [IO.File]::WriteAllText($ArquivoEnv, $Texto, (New-Object System.Text.UTF8Encoding($false)))
    Write-Ok "Token salvo no .env"
}

function Register-FaltaDoToken([string]$TokenRecusado) {
    if ($TokenRecusado) { Write-Erro "Formato de token inválido (deveria começar com hf_)." }
    Write-Aviso "Sem token: a separação de falantes não vai funcionar até ele ser configurado."
    $Pendencias.Add("Colocar o token em $ArquivoEnv (linha HF_TOKEN=...) e rodar: $Python baixar_modelos.py")
}

function Request-Token {
    Write-Host "  1) Crie um token do tipo 'Read' em: $UrlDoToken"
    Write-Host "  2) Aceite os termos do modelo em:   $UrlDosTermos"
    $Token = Read-TokenEscondido
    if ($Token -match $FormatoDoToken) {
        Save-Token $Token
        return $Token
    }
    Register-FaltaDoToken $Token
    return ""
}

function Get-TokenDoHuggingFace {
    # Devolve o token (do .env ou recém-colado), ou vazio se ficou faltando.
    Write-Passo "3/8 Token do Hugging Face (para a separação de falantes)"
    New-ArquivoEnv
    $Token = Get-TokenDoEnv
    if ($Token) {
        Write-Ok "HF_TOKEN presente no .env (valor não exibido)"
        return $Token
    }
    return Request-Token
}

# --- 4. Claude Code ----------------------------------------------------------------------------

function Install-ClaudeSeFaltar {
    if (Test-Path -LiteralPath $Claude) { return }
    Write-Aviso "Claude Code não encontrado em $Claude"
    if (Confirm-Pergunta "Instalar com o instalador oficial (https://claude.ai/install.ps1)?") {
        Invoke-RestMethod "https://claude.ai/install.ps1" | Invoke-Expression
    }
}

function Test-ClaudeComLogin {
    return (Test-Path -LiteralPath $LoginDoClaude) -or [bool]$env:ANTHROPIC_API_KEY
}

function Test-ClaudeNoPath {
    # Confere o PATH do usuário e o do sistema como estão gravados (não só o deste PowerShell).
    $Pastas = @("User", "Machine") | ForEach-Object { [Environment]::GetEnvironmentVariable("Path", $_) -split ";" }
    return [bool]($Pastas | Where-Object { $_.TrimEnd("\") -ieq $PastaDoClaude })
}

function Add-ClaudeAoPathDoUsuario {
    # Mantém o PATH do usuário como está gravado (com %VARIAVEIS%), só acrescenta a pasta no fim.
    $Ambiente = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
    $Atual = $Ambiente.GetValue("Path", "", [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
    $Ambiente.SetValue("Path", ($Atual.TrimEnd(";") + ";$PastaDoClaude"), [Microsoft.Win32.RegistryValueKind]::ExpandString)
    $Ambiente.Close()
    Write-Ok "Pasta do Claude acrescentada ao PATH do usuário (vale nos terminais abertos depois)"
}

function Repair-ClaudeNoPath {
    # O instalador oficial não põe a pasta no PATH; o projeto não precisa (usa o caminho fixo), você sim.
    if (Test-ClaudeNoPath) { return }
    Write-Aviso "$PastaDoClaude não está no PATH: o comando 'claude' não funciona no terminal."
    if (Confirm-Pergunta "Acrescentar ao PATH do usuário (não pede administrador)?") {
        Add-ClaudeAoPathDoUsuario
    }
}

function Test-LoginDoClaude {
    if (Test-ClaudeComLogin) { return }
    Write-Aviso "Claude Code ainda sem login."
    $Pendencias.Add("Fazer login no Claude Code: rode '$Claude' uma vez e siga as instruções")
}

function Test-ClaudeInstalado {
    if (-not (Test-Path -LiteralPath $Claude)) {
        $Pendencias.Add("Instalar o Claude Code: irm https://claude.ai/install.ps1 | iex")
        return
    }
    Write-Ok "Claude Code $(& $Claude --version | Select-Object -First 1)"
    Repair-ClaudeNoPath
    Test-LoginDoClaude
}

function Install-Claude {
    Write-Passo "4/8 Claude Code (gera os relatórios)"
    Install-ClaudeSeFaltar
    Test-ClaudeInstalado
}

# --- 5. Modelos --------------------------------------------------------------------------------

function Test-ModoDeDesenvolvedor {
    $Chave = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
    return (Get-ItemProperty $Chave -ErrorAction SilentlyContinue).AllowDevelopmentWithoutDevLicense -eq 1
}

function Write-AvisoDoModoDeDesenvolvedor {
    # Sem ele, baixar um modelo que falta falha com WinError 1314 (o cache do Hugging Face usa symlinks).
    if (Test-ModoDeDesenvolvedor) { return }
    Write-Aviso "Modo de Desenvolvedor desligado: se faltar baixar algum modelo, o download falha (WinError 1314)."
    Write-Aviso "Ligue em Configurações > Sistema > Para desenvolvedores > Modo de Desenvolvedor (pode desligar depois)."
}

function Get-MotivoParaPularModelos([string]$Token) {
    if ($SemModelos) { return "Pulado (-SemModelos). Depois: $Python baixar_modelos.py" }
    if (-not $Token) { return "Pulado: falta o token do Hugging Face." }
    return ""
}

function Invoke-BaixarModelos {
    Write-AvisoDoModoDeDesenvolvedor
    & $Python (Join-Path $Projeto "baixar_modelos.py")
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Modelos prontos"
        return
    }
    Write-Erro "Não foi possível baixar/conferir os modelos (veja as mensagens acima)."
    $Pendencias.Add("Resolver o erro acima (Modo de Desenvolvedor ligado?) e rodar: $Python baixar_modelos.py")
}

function Install-Modelos([string]$Token) {
    Write-Passo "5/8 Modelos de IA (~5 GB na primeira vez, ficam em ~\.cache\huggingface)"
    $MotivoParaPular = Get-MotivoParaPularModelos $Token
    if ($MotivoParaPular) {
        Write-Aviso $MotivoParaPular
        return
    }
    Invoke-BaixarModelos
}

# --- 6. Pastas de trabalho ---------------------------------------------------------------------

function New-PastasDeTrabalho {
    Write-Passo "6/8 Pastas de trabalho"
    $Criou = Test-ComandoFunciona { & $Python (Join-Path $Projeto "config.py") }
    if (-not $Criou) { Stop-Instalacao "Falha ao criar as pastas (rode '$Python config.py' para ver o erro)." }
    Write-Ok "Pastas prontas: Entrada, Brutas, Notas, Processados e logs em ~\Transcricoes"
}

# --- 7 e 8. Segundo plano e atalho (scripts próprios, também usáveis sozinhos) -------------------

function Invoke-ScriptDoProjeto([string]$Script, [string]$Pendencia) {
    # Roda um script do projeto; se ele falhar, a instalação segue e o problema vira pendência.
    try {
        & (Join-Path $Projeto $Script) -Projeto $Projeto | ForEach-Object { Write-Ok $_ }
    } catch {
        Write-Erro $_.Exception.Message
        $Pendencias.Add($Pendencia)
    }
}

function Register-SegundoPlano {
    Write-Passo "7/8 Observador em segundo plano (tarefa agendada Transcritor)"
    if ($SemServico) {
        Write-Aviso "Pulado (-SemServico). Para testar à mão: $Python observador.py"
        return
    }
    Invoke-ScriptDoProjeto "segundo_plano_windows.ps1" "Registrar o segundo plano: powershell -ExecutionPolicy Bypass -File segundo_plano_windows.ps1"
}

function New-AtalhoDaGravacao {
    Write-Passo "8/8 Atalho de teclado para gravar ($Tecla)"
    if ($SemAtalho) {
        Write-Aviso "Pulado (-SemAtalho)."
        return
    }
    if (-not (Confirm-Pergunta "Criar o atalho $Tecla para iniciar/parar a gravação?")) {
        Write-Aviso "Atalho não criado."
        return
    }
    Invoke-ScriptDoProjeto "atalho_windows.ps1" "Criar o atalho: powershell -ExecutionPolicy Bypass -File atalho_windows.ps1"
}

# --- Resumo ------------------------------------------------------------------------------------

function Write-Pendencias {
    Write-Host ""
    if ($Pendencias.Count -eq 0) {
        Write-Host "Instalação concluída!" -ForegroundColor Green
        return
    }
    Write-Host "Instalação concluída, com pendências:" -ForegroundColor Yellow
    $Pendencias | ForEach-Object { Write-Host "  - $_" }
}

function Write-ComoUsar {
    Write-Host ""
    Write-Host "Como usar:"
    Write-Host "  - Gravar uma reunião: $Tecla para começar e de novo para parar."
    Write-Host "  - Ou copie um áudio/vídeo para ~\Transcricoes\Entrada."
    Write-Host "  - Os relatórios aparecem em ~\Transcricoes\Notas."
    Write-Host "  - Acompanhar o observador: Get-Content ~\Transcricoes\logs\transcritor.log -Wait -Tail 20"
}

# --- Roteiro -----------------------------------------------------------------------------------

Set-Location -LiteralPath $Projeto
Write-Host "Transcritor Automático de Reuniões - instalação" -ForegroundColor White
Write-Host "Projeto: $Projeto"
Test-Sistema
Install-AmbientePython
$Token = Get-TokenDoHuggingFace
Install-Claude
Install-Modelos $Token
New-PastasDeTrabalho
Register-SegundoPlano
New-AtalhoDaGravacao
Write-Pendencias
Write-ComoUsar
