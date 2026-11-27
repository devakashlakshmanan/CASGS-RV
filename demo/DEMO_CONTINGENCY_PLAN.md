# CASGS-RV Demonstration Contingency Plan

| Potential Issue | Immediate Mitigation | Fallback Material (Clearly Labeled) |
|---|---|---|
| **Slow live simulation (>15 s)** | Narrate the 3-gate verification architecture while spinner runs | Pre-run `Nominal Load Step` before jury enters so `Verification Intelligence` is cached in session state |
| **Dashboard startup failure / port busy** | Run `.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502` | Present `results/refined/final_report/CASGS_RV_Final_Report.md` and recorded PNG plots in `results/refined/final_benchmark/` |
| **Model or dependency error** | Run `run_validation.bat --quick` to pinpoint issue | Extract `CASGS_RV_Final_POC_v1.0.zip` into a clean folder and run `setup_environment.bat` |
| **Browser rendering / projector resolution issue** | Collapse sidebar (`>` icon) or zoom browser to `90%`; `.telemetry-grid` auto-reflows | Switch to `1280×720` or use light theme (already default `#FFFFFF` / `#F1F5F9` for high projector contrast) |
| **Unexpected HOLD or TRIP during live demo** | Explain transparently as genuine safety gate or protection behaviour | Point to `demo/DEMO_SCENARIOS.md` and recorded 216-run evidence on `Performance Analytics` |
| **No internet connectivity** | Zero impact: all models, datasets, CSS, and Plotly JS bundle run 100% locally | N/A |
