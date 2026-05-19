@echo off
chcp 65001 > nul
echo ============================================
echo   Cyber-Steppe Runner - Run Tests
echo ============================================
echo.
set VENV_DIR=%~dp0.venv
if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo [ERROR] No .venv found. Run setup_and_run.bat first.
    pause
    exit /b 1
)
cd /d "%~dp0"
"%VENV_DIR%\Scripts\python.exe" -m unittest tests/test_logic.py -v
pause
