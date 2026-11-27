# Unresolved Issues & Scope Boundaries

1. **Browser Visual Screenshot Automation (NOT TESTED):** Playwright/Selenium are not installed in the offline Python environment; dashboard functionality and session-state persistence were verified via `streamlit.testing.v1.AppTest` and live HTTP 200 checks.
2. **Real-Time Freshness Ineligibility:** Python 9-case digital twin replay requires ~140–180 ms (> 5 ms freshness window); `0 / 36` runs are strict real-time eligible.
3. **Combined-Disturbance Recovery Limitation:** Extreme simultaneous load step + grid sag + low capacitance trips all 6 evaluated controllers due to physical `±45 A` converter limits.
4. **Gate 2 Conservatism:** Full CASGS-RV accepted 0 candidates in the 48-candidate ablation pool.
5. **Hardware / HIL Validation:** Not performed (offline Python SIL proof of concept only).
