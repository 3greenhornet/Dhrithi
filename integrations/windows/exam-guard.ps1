<#
Assessment mode, the Windows part. Exam-Mode.bat and Exam-Over.bat in the project
root call this; the popup's "Before an exam" button does the same for everything
that lives in the browser.

Without -Back: pauses the Dhriti Guard task and takes its rules out of the
browsers, so the laptop is exam-safe even with the extension switched off. The
guard's task re-applies every two minutes, so it is disabled, not merely stopped —
and it is never uninstalled: its state, its lists and its copy in Program Files
stay as they are. The research hosts block (~\.dhriti\hosts\APPLIED), when it was
applied, is lifted too; bring it back with hosts-block.ps1 -Apply if it is wanted.

With -Back: the task is enabled and started again, and its rules return on that
run. Only Dhriti's own rules are ever touched (the guard's -Clear keeps every
policy written by anything else).

Needs admin only for the work itself, asks Windows for that itself, and asks
nothing when there is nothing to do.
#>
param([switch]$Back)
$ErrorActionPreference = 'Stop'

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if ($admin) {
    try {
        if ($Back) {
            Enable-ScheduledTask -TaskName 'Dhriti Guard' | Out-Null
            Start-ScheduledTask -TaskName 'Dhriti Guard'
        } else {
            Stop-ScheduledTask -TaskName 'Dhriti Guard' -ErrorAction SilentlyContinue
            Disable-ScheduledTask -TaskName 'Dhriti Guard' | Out-Null
            $dir = Join-Path $env:ProgramFiles 'Dhriti Guard'
            if (Test-Path (Join-Path $dir 'guard.ps1')) {
                & (Join-Path $dir 'guard.ps1') -Clear
                $left = $null
                try { $left = (Get-Content (Join-Path $dir 'status.json') -Raw | ConvertFrom-Json).errors } catch {}
                if ($left) { throw "some browser rules could not be taken out; run this again" }
            }
            $hosts = Join-Path $env:USERPROFILE '.dhriti\hosts\APPLIED'
            if (Test-Path $hosts) {
                & (Join-Path $PSScriptRoot 'hosts-block.ps1') -Restore
                Write-Host 'The research hosts block was lifted; hosts-block.ps1 -Apply brings it back.'
            }
        }
    } catch { Write-Host "Not changed: $_" -ForegroundColor Red }
    Start-Sleep -Seconds 2
    exit 0
}

# Not admin: decide first whether there is anything to ask permission for.
$task = Get-ScheduledTask -TaskName 'Dhriti Guard' -ErrorAction SilentlyContinue
if (-not $task) {
    Write-Host 'The Windows lock is not installed; nothing to lift.' -ForegroundColor Green
    exit 0
}
if (-not $Back) {
    Start-Process powershell.exe -Verb RunAs -Wait -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    Write-Host 'The Windows lock is paused; its rules are out of the browsers.' -ForegroundColor Green
} elseif ($task.State -eq 'Disabled') {
    Start-Process powershell.exe -Verb RunAs -Wait -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Back"
    Write-Host 'The Windows lock is back on; its rules return within two minutes.' -ForegroundColor Green
} else {
    Write-Host 'The Windows lock is already on.' -ForegroundColor Green
}
