@echo off
chcp 65001 > nul
echo ============================================
echo   Cyber-Steppe Runner - Setup and Launch
echo ============================================
echo.

set PYTHON=C:\Users\zanet\AppData\Local\Programs\Python\Python312\python.exe
set VENV_DIR=%~dp0.venv

echo [1/3] Creating virtual environment...
if exist "%VENV_DIR%\Scripts\python.exe" (
    echo      .venv already exists, skipping creation.
) else (
    "%PYTHON%" -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo [ERROR] Failed to create venv. Is Python installed?
        pause
        exit /b 1
    )
    echo      Done.
)

echo.
echo [2/3] Installing dependencies...
"%VENV_DIR%\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%VENV_DIR%\Scripts\python.exe" -m pip install pygame requests pandas matplotlib --quiet
if errorlevel 1 (
    echo [ERROR] pip install failed.
    pause
    exit /b 1
)
echo      Done.

echo.
echo [3/3] Launching game...
echo      Press SPACE or UP arrow to jump.
echo      Press ESC after game over to see the leaderboard.
echo.
cd /d "%~dp0"
"%VENV_DIR%\Scripts\python.exe" main.py
pause
