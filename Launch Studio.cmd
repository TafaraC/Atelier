@echo off
cd /d "%~dp0"
where pythonw.exe >nul 2>nul
if errorlevel 1 (
    python -m game_studio --studio
    if errorlevel 1 pause
) else (
    start "" pythonw.exe -m game_studio --studio
)
