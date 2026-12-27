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
$backupDir = Join-Path $env:USERPROFILE ".dhriti"
$backupFile = Join-Path $backupDir "urlblocklist_backup.json"

if (-not (Test-Path $keyPath)) {
    Write-Host "URLBlocklist key is not present (already lifted)." -ForegroundColor Yellow
    Start-Sleep -Seconds 2
    exit 0
}

New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
$props = Get-ItemProperty -Path $keyPath
$entries = @{}
foreach ($p in $props.PSObject.Properties) {
    if ($p.Name -match '^\d+$') {
        $entries[$p.Name] = [string]$p.Value
    }
}

$entries | ConvertTo-Json -Depth 2 | Set-Content -Path $backupFile -Encoding UTF8
Remove-Item -Path $keyPath -Recurse -Force
Write-Host "Backed up $($entries.Count) entries to $backupFile and lifted URLBlocklist." -ForegroundColor Green
Write-Host "Restart Brave (or open brave://policy and click Reload policies) for changes to take effect." -ForegroundColor Cyan
Start-Sleep -Seconds 3
