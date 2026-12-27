# Backs up and removes Brave's HKLM URLBlocklist policy (requires standard Windows UAC prompt).
# Does NOT touch Chrome/Firefox or any other policy key.
$ErrorActionPreference = "Stop"

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`"" -Verb RunAs
    exit 0
}

$keyPath = "HKLM:\SOFTWARE\Policies\BraveSoftware\Brave\URLBlocklist"
$regKey = "HKLM\SOFTWARE\Policies\BraveSoftware\Brave\URLBlocklist"
$backupDir = Join-Path $env:USERPROFILE ".dhriti"
$backupFile = Join-Path $backupDir "urlblocklist_backup.json"
$logFile = Join-Path $backupDir "guard_last.log"

New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
try {
    if (-not (Test-Path $keyPath)) {
        "$(Get-Date -Format o) already absent" | Set-Content -Path $logFile -Encoding UTF8
        Write-Host "URLBlocklist key is not present (already lifted)." -ForegroundColor Yellow
        Start-Sleep -Seconds 2
        exit 0
    }

    $props = Get-ItemProperty -Path $keyPath
    $entries = @{}
    foreach ($p in $props.PSObject.Properties) {
        if ($p.Name -match '^\d+$') {
            $entries[$p.Name] = [string]$p.Value
        }
    }
    $entries | ConvertTo-Json -Depth 2 | Set-Content -Path $backupFile -Encoding UTF8

    & reg.exe delete $regKey /f 2>&1 | Tee-Object -Variable regOut | Out-Null
    $rc = $LASTEXITCODE
    if ($rc -ne 0 -or (Test-Path $keyPath)) {
        "$(Get-Date -Format o) FAILED rc=$rc out=$($regOut -join ' ')" | Set-Content -Path $logFile -Encoding UTF8
        Write-Host "Failed to remove $regKey (rc=$rc): $($regOut -join ' ')" -ForegroundColor Red
        Start-Sleep -Seconds 5
        exit 1
    }

    "$(Get-Date -Format o) OK removed $($entries.Count) entries" | Set-Content -Path $logFile -Encoding UTF8
    Write-Host "Backed up $($entries.Count) entries to $backupFile and lifted URLBlocklist." -ForegroundColor Green
    Write-Host "Open brave://policy and click Reload policies (or restart Brave once)." -ForegroundColor Cyan
    Start-Sleep -Seconds 3
} catch {
    "$(Get-Date -Format o) EXCEPTION $($_.Exception.Message)" | Set-Content -Path $logFile -Encoding UTF8
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Start-Sleep -Seconds 5
    exit 1
}
