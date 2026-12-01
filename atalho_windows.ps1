# Cria (ou remove, com -Remover) o atalho de gravação no Menu Iniciar do usuário.
#
# O atalho roda "venv\Scripts\pythonw.exe gravar.py" (sem janela) com a tecla Ctrl+Shift+Alt+F7.
# O Windows só ativa teclas de atalho de arquivos .lnk que estejam no Menu Iniciar ou na Área de
# Trabalho. Idempotente: rodar de novo apenas atualiza o atalho. Usado também pelo install.ps1 (T23).
#
# Uso:  powershell -NoProfile -ExecutionPolicy Bypass -File atalho_windows.ps1 [-Remover]
# Salvo em UTF-8 com BOM: sem ele, o PowerShell 5.1 lê os acentos como cp1252.

param(
    [string]$Projeto = $PSScriptRoot,
    [switch]$Remover
)

$ErrorActionPreference = "Stop"

$Tecla = "CTRL+SHIFT+ALT+F7"
$PastaDoMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "Transcritor"
$Atalho = Join-Path $PastaDoMenu "Gravar reunião.lnk"
$Python = Join-Path $Projeto "venv\Scripts\pythonw.exe"
$Gravar = Join-Path $Projeto "gravar.py"
$JanelaMinimizada = 7

function Remove-AtalhoDeGravacao {
    if (Test-Path -LiteralPath $PastaDoMenu) {
        Remove-Item -LiteralPath $PastaDoMenu -Recurse -Force
    }
    Write-Output "Atalho de gravação removido."
}

function Assert-ProjetoInstalado {
    foreach ($Arquivo in @($Python, $Gravar)) {
        if (-not (Test-Path -LiteralPath $Arquivo)) {
            throw "Não encontrei $Arquivo. Crie o venv e instale as dependências antes (veja o README)."
        }
    }
}

function New-AtalhoDeGravacao {
    New-Item -ItemType Directory -Force -Path $PastaDoMenu | Out-Null
    $Shell = New-Object -ComObject WScript.Shell
    $Lnk = $Shell.CreateShortcut($Atalho)
    $Lnk.TargetPath = $Python
    $Lnk.Arguments = "`"$Gravar`""
    $Lnk.WorkingDirectory = $Projeto
    $Lnk.Hotkey = $Tecla
    $Lnk.WindowStyle = $JanelaMinimizada
    $Lnk.Description = "Liga e desliga a gravação da reunião (microfone + áudio do sistema)"
    $Lnk.Save()
    Write-Output "Atalho criado: $Atalho ($Tecla)"
}

if ($Remover) {
    Remove-AtalhoDeGravacao
    exit 0
}
Assert-ProjetoInstalado
New-AtalhoDeGravacao
