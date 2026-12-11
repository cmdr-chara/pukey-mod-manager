@echo off
rem Starts the Mod Manager from this folder (ModManager\ next to the game folder).
cd /d "%~dp0"
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0app\main.py"
) else (
    python "%~dp0app\main.py"
)
