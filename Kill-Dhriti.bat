@echo off
echo ===================================================
echo Stopping Dhriti daemon and all background processes...
echo ===================================================
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like '*dhriti*' } | ForEach-Object { Write-Host ('Stopping PID ' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Write-Host '`n[OK] All Dhriti background processes terminated. Ports 7311 and 8765 freed.' -ForegroundColor Green"
if exist "%~dp0integrations\windows\exam-guard.ps1" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0integrations\windows\exam-guard.ps1"
)
echo.
pause
