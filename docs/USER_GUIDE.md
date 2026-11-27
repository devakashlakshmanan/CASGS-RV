# CASGS-RV Dashboard User Guide

## 1. Installation & Startup
1. Run `setup_environment.bat` (creates `.venv` and installs pinned packages from `requirements.txt`).
2. Run `launch_dashboard.bat` to start the Streamlit server locally at `http://localhost:8501`.
3. The dashboard opens in **Light Industrial Theme** by default. You may toggle Dark/Light mode anytime via **Settings (⋮) → Theme** in the top-right corner.

## 2. Dashboard Navigation (6 Pages)
1. **System Overview:** Displays nominal EV charger specs (`30 kW`, `800 V`, `2.0 mF`, `±45 A`), the closed-loop Graphviz architecture diagram, consolidated 216-run benchmark KPIs, and technical limitations.
2. **Plant Simulation:** Select a disturbance scenario (e.g., `Nominal Load Step`, `Full Load Increase`, `Sensor Noise`, `Combined Disturbances`) and noise seed, then click **⚡ Run CASGS-RV Simulation**.
   - **Waveforms & Transients:** Compare Startup PI vs CASGS-RV DC-link voltage and current against soft (`760–840 V`) and hard (`720–880 V`) limits.
   - **Bumpless Gain Deployment:** Inspect stepwise `Kp(t)` and `Ki(t)` transitions and deployment logs.
   - **Runtime Safety & Protection:** View the chronological safety event timeline and download `runtime_safety_log.csv`.
   - **Paired Performance Diagnostics:** Compare IAE, settling time, overshoot/undershoot, and violations.
3. **Verification Intelligence:** Inspect the simulation stored in session state:
   - RLS capacitance estimate (`mF`), convergence status, and independent validation residual.
   - Select any shortlisted GP candidate to inspect **Gate 1, Gate 2, and Gate 3** decisions, the 4 **Certainty Gauges** (`0.70` threshold), the **2D Safe Region Map**, and the **9-Case Digital Twin Replay Matrix**.
4. **Performance Analytics:** Filter the 216-run comparative benchmark across All (`36` runs/controller), Known (`24`), or Held-out (`12`) conditions, plot any metric, and inspect paired improvements.
5. **Gate Ablation:** Explore the 48-candidate counterfactual ablation study showing why Gate 3 uniquely blocked **Candidate #33** after it passed Gates 1 and 2.
6. **Technical Report:** View and download the consolidated Markdown report (`CASGS_RV_Final_Report.md`) and `final_key_metrics.csv`.

## 3. Interpreting Decisions
- **APPROVE:** All 3 gates passed; rate-limited bumpless deployment initiated at `t = 0.10 s` (offline simulation approval).
- **HOLD:** A gate or validation check withheld approval (e.g., low certainty, high noise, out-of-domain, or failed twin replay). System safely retains `STARTUP_KP` / `STARTUP_KI`.
- **Real-Time Eligibility (INELIGIBLE):** Indicates replay latency (~150 ms) exceeded the strict `5 ms` freshness limit; results represent offline simulation validation.

## 4. Troubleshooting
- **Port 8501 in use:** Close any prior Streamlit window or run `streamlit run app.py --server.port 8502`.
- **Verification page says "No simulation has been run yet":** Go to **Plant Simulation** and click **Run CASGS-RV Simulation** first.
