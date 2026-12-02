# Registra (ou remove, com -Remover) o observador em segundo plano: a tarefa "Transcritor" do Agendador.
#
# Equivale ao serviço systemd do Linux (transcritor.service). A tarefa roda
# "venv\Scripts\pythonw.exe observador.py" (sem janela) na pasta do projeto, a partir do logon do
# usuário, sem limite de tempo e sem precisar de administrador.
#
# Para voltar sozinho se o observador cair: o "reiniciar se falhar" do Agendador só age quando a
# tarefa não consegue iniciar, não quando o programa morre depois. Por isso a tarefa tenta iniciar
# de novo a cada minuto; enquanto o observador está rodando, a tentativa é ignorada (IgnoreNew).
# Idempotente: rodar de novo apenas atualiza a tarefa e a (re)inicia. Usado também pelo install.ps1 (T23).
#
# Uso:  powershell -NoProfile -ExecutionPolicy Bypass -File segundo_plano_windows.ps1 [-Remover]
#
# Comandos equivalentes aos do systemd (systemctl --user ... transcritor):
#   ver estado   Get-ScheduledTask Transcritor | Get-ScheduledTaskInfo   (e o log em ~\Transcricoes\logs)
#   parar        Stop-ScheduledTask Transcritor     (volta em até 1 minuto; para de vez: Disable)
#   iniciar      Start-ScheduledTask Transcritor
#   reiniciar    Stop-ScheduledTask Transcritor; Start-ScheduledTask Transcritor
#   desativar    Disable-ScheduledTask Transcritor  (reativar: Enable-ScheduledTask Transcritor)
#
# Salvo em UTF-8 com BOM: sem ele, o PowerShell 5.1 lê os acentos como cp1252.

param(
    [string]$Projeto = $PSScriptRoot,
    [switch]$Remover
)

$ErrorActionPreference = "Stop"

$NomeDaTarefa = "Transcritor"
$Python = Join-Path $Projeto "venv\Scripts\pythonw.exe"
$Observador = Join-Path $Projeto "observador.py"
$Usuario = "$env:USERDOMAIN\$env:USERNAME"
$IntervaloEntreTentativas = New-TimeSpan -Minutes 1
$SemLimiteDeTempo = [TimeSpan]::Zero
# O padrão do Agendador é 7 (abaixo do normal), que também baixa a prioridade de disco e de memória e
# deixa a transcrição bem mais lenta (o modelo demora a carregar). 4 é a prioridade normal.
$PrioridadeNormal = 4

function Remove-TarefaDoObservador {
    if (Get-ScheduledTask -TaskName $NomeDaTarefa -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $NomeDaTarefa
        Unregister-ScheduledTask -TaskName $NomeDaTarefa -Confirm:$false
    }
    Write-Output "Tarefa $NomeDaTarefa removida."
}

function Assert-ProjetoInstalado {
    foreach ($Arquivo in @($Python, $Observador)) {
        if (-not (Test-Path -LiteralPath $Arquivo)) {
            throw "Não encontrei $Arquivo. Crie o venv e instale as dependências antes (veja o README)."
        }
    }
}

function New-GatilhosDoObservador {
    # No logon: sobe na hora. A cada minuto, desde o registro e para sempre: volta se tiver caído
    # (a repetição de um gatilho de logon só valeria a partir do próximo logon).
    $NoLogon = New-ScheduledTaskTrigger -AtLogOn -User $Usuario
    $ACadaMinuto = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval $IntervaloEntreTentativas
    return @($NoLogon, $ACadaMinuto)
}

function New-ConfiguracaoDaTarefa {
    return New-ScheduledTaskSettingsSet -ExecutionTimeLimit $SemLimiteDeTempo -Priority $PrioridadeNormal -MultipleInstances IgnoreNew `
        -RestartCount 3 -RestartInterval $IntervaloEntreTentativas -StartWhenAvailable `
        -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
}

function Register-TarefaDoObservador {
    $Acao = New-ScheduledTaskAction -Execute $Python -Argument "`"$Observador`"" -WorkingDirectory $Projeto
    $Quem = New-ScheduledTaskPrincipal -UserId $Usuario -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $NomeDaTarefa -Action $Acao -Trigger (New-GatilhosDoObservador) `
        -Settings (New-ConfiguracaoDaTarefa) -Principal $Quem -Force `
        -Description "Observador do transcritor de reuniões (pasta Transcricoes\Entrada)" | Out-Null
    Write-Output "Tarefa $NomeDaTarefa registrada: sobe no logon e volta em até 1 minuto se cair."
}

function Get-ProcessosDoObservador {
    # O pythonw do venv é um lançador que abre o Python de verdade como filho: os dois aparecem aqui.
    $Filtro = "Name like 'python%' and CommandLine like '%observador.py%'"
    return @(Get-CimInstance Win32_Process -Filter $Filtro | Where-Object { $_.CommandLine -like "*$Observador*" })
}

function Wait-ObservadorEncerrado {
    # Ao parar a tarefa, o filho morre um instante depois do lançador; antes disso a trava segue tomada.
    $Prazo = (Get-Date).AddSeconds(15)
    while ((Get-ProcessosDoObservador).Count -gt 0 -and (Get-Date) -lt $Prazo) {
        Start-Sleep -Milliseconds 500
    }
}

function Restart-TarefaDoObservador {
    Stop-ScheduledTask -TaskName $NomeDaTarefa
    Wait-ObservadorEncerrado
    Start-ScheduledTask -TaskName $NomeDaTarefa
    Write-Output "Observador iniciado. Confira com: Get-ScheduledTask $NomeDaTarefa | Get-ScheduledTaskInfo"
}

if ($Remover) {
    Remove-TarefaDoObservador
    exit 0
}
Assert-ProjetoInstalado
Register-TarefaDoObservador
Restart-TarefaDoObservador
