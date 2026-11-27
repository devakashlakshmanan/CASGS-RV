@echo off
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found. Run scripts\setup_environment.bat first.
    exit /b 1
)

set MODE=%1
if "%MODE%"=="" set MODE=--quick

echo Running CASGS-RV Final Validation (%MODE%)...
echo Output directory: "%CD%\final_validation"
".venv\Scripts\python.exe" scripts\run_final_validation.py %MODE%
set EXIT_CODE=%ERRORLEVEL%

if %EXIT_CODE% NEQ 0 (
    echo [FAIL] Validation finished with exit code %EXIT_CODE%.
    exit /b %EXIT_CODE%
)

echo [PASS] Validation completed successfully.
exit /b 0
