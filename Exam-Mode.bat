@echo off
echo ===================================================
echo  Assessment mode: making the laptop exam-safe.
echo  No popups, no extension, nothing running in the
echo  background. Nothing of yours is deleted.
echo ===================================================
echo.

rem 1. The background program, stopped its own clean way first when it runs.
powershell -NoProfile -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:7311/api/daemon/stop' -Method Post -TimeoutSec 3 | Out-Null } catch {}"
timeout /t 2 /nobreak >nul

rem 2. Whatever still carries the name, force-stopped (the same as Kill-Dhriti.bat).
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like '*dhriti*' } | ForEach-Object { Write-Host ('Stopping PID ' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

rem 3. The Windows lock, when it is installed: paused and its rules taken out of
rem    the browsers (its task re-applies every two minutes, so it is disabled,
rem    never uninstalled). Windows asks for permission once: say Yes.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0integrations\windows\exam-guard.ps1"

echo.
echo ---------------------------------------------------
echo  One step left, in the browser. Turn Dhriti's
echo  switch off on the extensions page:
echo.
echo     chrome://extensions     (Edge: edge://extensions)
echo.
echo  Then close and open the browser once, and the
echo  laptop is exam-safe: no popup, no extension,
echo  no background program, no lock.
echo.
echo  After the exam: Exam-Over.bat brings everything
echo  back, exactly as it was.
echo ---------------------------------------------------
pause
