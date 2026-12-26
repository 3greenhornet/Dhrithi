@echo off
cd /d "%~dp0"
rem Registers the launcher for the browser (com.dhriti.host), so the extension's
rem Repair button can start Dhriti again by itself. Written fresh at every start:
rem no admin needed, finds the extension in every browser profile, changes nothing
rem else. When it is already right, it just writes the same thing again.
python -m dhriti.native_host --install >nul 2>&1
start "" pythonw -m dhriti.app
