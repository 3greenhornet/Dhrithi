@echo off
echo ===================================================
echo  The exam is over: bringing Dhriti back.
echo ===================================================
echo.

rem 1. The Windows lock, when it was paused for the exam: on again.
rem    (Its task applies the rules itself, within two minutes.)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0integrations\windows\exam-guard.ps1" -Back

rem 2. The background program, started again (the same as Dhriti.bat).
call "%~dp0Dhriti.bat"
timeout /t 5 /nobreak >nul

echo.
echo ---------------------------------------------------
echo  In the browser, one step: turn Dhriti's switch
echo  back on, on the extensions page:
echo.
echo     chrome://extensions     (Edge: edge://extensions)
echo.
echo  Everything is back: the background program,
echo  the app on 127.0.0.1:7311, and the Windows lock
echo  within two minutes.
echo ---------------------------------------------------
pause
