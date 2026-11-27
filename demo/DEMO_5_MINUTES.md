# CASGS-RV 5-Minute Standard Jury Demonstration

- **0:00–0:50 | System Overview:** Explain EV charger DC-link regulation (`800 V`, `760–840 V` soft, `720–880 V` hard), architectural separation between deterministic PI and supervisory AI, and key limitations.
- **0:50–2:15 | Plant Simulation — Scenario A (`Nominal Load Step`, Seed `2029`):** Run live (~8–10 s). Show voltage/current waveform comparison, bumpless `Kp(t)/Ki(t)` transition (`< 1e-8 A` jump), and paired IAE reduction (~34%).
- **2:15–3:15 | Verification Intelligence:** Inspect RLS capacitance estimation, independent validation residual, Gate 1–3 pipeline, 4 Certainty Gauges, Safe Region Map, and 9-case Replay Matrix.
- **3:15–4:10 | Plant Simulation — Scenario B (`Sensor Noise`, Seed `2029`):** Run live (~4 s). Show intentional `HOLD` at Gate 2 (`gain_updates = 0`), proving CASGS-RV retains safe startup gains when sensor certainty degrades.
- **4:10–5:00 | Performance Analytics & Gate Ablation:** Show 6-controller benchmark (`91.67%` safe rate, `76.58%` violation reduction vs Unfiltered GP) and **Candidate #33** ablation proof + Phase 2–6 industrial roadmap.
