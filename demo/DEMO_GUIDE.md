# CASGS-RV Jury Demonstration Guide (TECHgium 10th Edition)

## Core Technical Narrative
1. **Why fixed PI is insufficient:** EV charger DC-link capacitance can vary ±30% and load steps/grid sags vary widely; fixed gains trade off fast recovery against overshoot risk.
2. **Why raw AI is unsafe:** Directly deploying Gaussian Process (GP) gains without verification caused **76.58% more constraint violations** and **50.60% higher worst voltage deviation** in our benchmark.
3. **Architectural separation:** Fast deterministic PI (`0.1 ms`) runs the power stage; slow supervisory AI only proposes `(Kp, Ki)` updates through three sequential safety gates.
4. **3-Gate Verification + RLS:** Gate 1 (empirical safe region), Gate 2 (multi-factor certainty `>= 0.70`), and Gate 3 (9-case digital twin replay parameterized by noise-robust RLS + independent validation).
5. **Bumpless deployment & runtime safety:** Approved gains ramp along verified safe paths (`< 1e-8 A` jump), guarded by continuous runtime oscillation/trip protection.
6. **Honest scope:** Offline Python SIL POC (`DT = 0.1 ms`); Python replay (~150 ms) exceeds the 5 ms real-time freshness window, establishing the Phase 2–6 industrial roadmap.

## Pre-Demo Checklist
- Run `launch_dashboard.bat` 5 minutes prior and confirm `http://localhost:8501` loads in Light Industrial Theme.
- Pre-run `Nominal Load Step` (Seed `2029`) once so `Verification Intelligence` is populated if jumping straight to Gate inspection.
- Keep `demo/VERIFIED_DEMO_METRICS.csv` and `demo/JURY_QA.md` open for quick reference.
