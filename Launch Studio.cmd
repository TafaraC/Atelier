@echo off
cd /d "%~dp0"
where pythonw.exe >nul 2>nul
if errorlevel 1 (
    python -m atelier --studio
    if errorlevel 1 pause
) else (
    start "" pythonw.exe -m atelier --studio
)
