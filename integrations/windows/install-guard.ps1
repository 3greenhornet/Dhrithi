<#
Installs Dhriti Guard (see dhriti-guard.ps1). Needs admin; asks Windows for it itself.
Re-running it updates the installed copy and keeps its state.
#>
param([string] $DhritiHome = (Join-Path $env:USERPROFILE '.dhriti'))
$ErrorActionPreference = 'Stop'
$me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    # -DhritiHome is passed on: the elevated account may be a different user.
    Start-Process powershell.exe -Verb RunAs -Wait -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -DhritiHome `"$DhritiHome`""
    exit
}
try {
    $dir = Join-Path $env:ProgramFiles 'Dhriti Guard'
    New-Item -ItemType Directory -Force $dir | Out-Null
    # SYSTEM runs what is in here, so only admins may write to it.
    & icacls.exe $dir /inheritance:r /grant '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
    if ($LASTEXITCODE) { throw 'could not protect the folder' }
    Copy-Item (Join-Path $PSScriptRoot 'dhriti-guard.ps1') (Join-Path $dir 'guard.ps1') -Force
    Copy-Item (Join-Path $PSScriptRoot 'uninstall-guard.ps1') $dir -Force
    [IO.File]::WriteAllText((Join-Path $dir 'config.json'), (@{ home = $DhritiHome } | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))

    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $action = New-ScheduledTaskAction -Execute $exe -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$dir\guard.ps1`""
    $every = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 2)
    $boot = New-ScheduledTaskTrigger -AtStartup
    $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
    $who = New-ScheduledTaskPrincipal -UserId 'S-1-5-18' -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName 'Dhriti Guard' -Action $action -Trigger $boot, $every -Settings $set -Principal $who -Force `
        -Description 'Keeps the Dhriti block list in the browsers, with or without the extension.' | Out-Null
    Start-ScheduledTask -TaskName 'Dhriti Guard'
    Write-Host 'Dhriti Guard is installed.' -ForegroundColor Green
    Start-Sleep 3
} catch {
    Write-Host "Install failed: $_" -ForegroundColor Red
    Read-Host 'Press Enter to close'
    exit 1
}
