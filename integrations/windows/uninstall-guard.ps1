<#
Removes Dhriti Guard and every browser rule it wrote. Works without Dhriti running.
Needs admin; asks Windows for it itself. Other browser policies are left alone.
#>
$ErrorActionPreference = 'Stop'
$me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Start-Process powershell.exe -Verb RunAs -Wait -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit
}
try {
    $dir = Join-Path $env:ProgramFiles 'Dhriti Guard'
    if (Get-ScheduledTask -TaskName 'Dhriti Guard' -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName 'Dhriti Guard' -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName 'Dhriti Guard' -Confirm:$false
    }
    if (Test-Path "$dir\guard.ps1") {
        & "$dir\guard.ps1" -Clear
        $left = (Get-Content "$dir\status.json" -Raw | ConvertFrom-Json).errors
        if ($left) { throw 'some browser rules could not be removed; the folder was kept, run this again' }
    }
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
    Write-Host 'Dhriti Guard is removed.' -ForegroundColor Green
} catch { Write-Host "Uninstall failed: $_" -ForegroundColor Red }
Read-Host 'Press Enter to close'
