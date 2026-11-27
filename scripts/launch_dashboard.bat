@echo off
setlocal
cd /d "%~dp0.."

echo ============================================================
echo CASGS-RV Industrial Control Dashboard Launcher
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found. Run setup_environment.bat first.
    exit /b 1
)

if not exist "app.py" (
    echo [ERROR] app.py not found in "%~dp0".
    exit /b 1
)

if not exist "models\gp_refined_model.joblib" (
    echo [ERROR] Required GP model models\gp_refined_model.joblib is missing.
    exit /b 1
)

if not exist "results\refined\final_benchmark\final_controller_summary.csv" (
    echo [ERROR] Required benchmark dataset is missing.
    exit /b 1
)

echo Starting CASGS-RV Streamlit Dashboard on http://localhost:8501 ...
".venv\Scripts\python.exe" -m streamlit run app.py --server.address localhost --server.port 8501 --server.headless true
if errorlevel 1 (
    echo [ERROR] Streamlit exited with an error.
    exit /b 1
)
exit /b 0
