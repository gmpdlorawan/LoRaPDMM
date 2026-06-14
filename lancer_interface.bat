@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH.
    pause
    exit /b 1
)
python interface_simulation.py
if errorlevel 1 (
    echo [ERREUR] L'interface a quitte avec une erreur.
    pause
    exit /b 1
)
exit /b 0
