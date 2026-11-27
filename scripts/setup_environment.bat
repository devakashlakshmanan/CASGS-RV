@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo ============================================================
echo CASGS-RV Environment Setup
echo ============================================================

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python executable not found in PATH. Please install Python 3.11+.
    exit /b 1
)

python --version

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment in .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        exit /b 1
    )
) else (
    echo Existing .venv found. Skipping recreation.
)

echo Checking/installing dependencies from requirements.txt...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    exit /b 1
)

echo Verifying dependency consistency...
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 (
    echo [ERROR] Dependency consistency check failed.
    exit /b 1
)

echo Configuring src/ package path in .venv...
(
    echo %CD%\src
    echo %CD%
) > ".venv\Lib\site-packages\casgs_rv.pth"

echo [OK] Environment setup complete.
exit /b 0
