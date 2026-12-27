# Restores Brave's HKLM URLBlocklist policy from ~/.dhriti/urlblocklist_backup.json (standard Windows UAC prompt).
$ErrorActionPreference = "Stop"

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`"" -Verb RunAs
    exit 0
}

$keyPath = "HKLM:\SOFTWARE\Policies\BraveSoftware\Brave\URLBlocklist"
$backupFile = Join-Path $env:USERPROFILE ".dhriti\urlblocklist_backup.json"

if (-not (Test-Path $backupFile)) {
    Write-Host "Backup file not found: $backupFile" -ForegroundColor Red
    Start-Sleep -Seconds 3
    exit 1
}

$json = Get-Content -Path $backupFile -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not (Test-Path $keyPath)) {
    New-Item -Path $keyPath -Force | Out-Null
}

$count = 0
foreach ($p in $json.PSObject.Properties) {
    if ($p.Name -match '^\d+$') {
        New-ItemProperty -Path $keyPath -Name $p.Name -Value ([string]$p.Value) -PropertyType String -Force | Out-Null
        $count++
    }
}

Write-Host "Restored $count entries into $keyPath." -ForegroundColor Green
Write-Host "Restart Brave (or open brave://policy and click Reload policies) for changes to take effect." -ForegroundColor Cyan
Start-Sleep -Seconds 3
