@echo off
REM Double-click to toggle Brave's HKLM URLBlocklist policy with a standard Windows UAC prompt.
setlocal
set "DIR=%~dp0"
if /I "%~1"=="off" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%DIR%guard_off.ps1"
  exit /b %ERRORLEVEL%
)
if /I "%~1"=="on" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%DIR%guard_on.ps1"
  exit /b %ERRORLEVEL%
)
echo Usage: guard_toggle.bat off  (lift policy)
echo        guard_toggle.bat on   (restore policy)
echo.
choice /C LR /N /M "Press [L] to Lift URLBlocklist, or [R] to Restore it: "
if errorlevel 2 (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%DIR%guard_on.ps1"
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%DIR%guard_off.ps1"
)
