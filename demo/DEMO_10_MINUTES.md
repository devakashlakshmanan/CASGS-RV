# CASGS-RV 10-Minute Detailed Technical Demonstration

- **0:00–1:20 | System Overview & Problem Framing:** Walk through nominal specs (`30 kW`, `800 V`, `2 mF`, `±45 A`), closed-loop Graphviz diagram, and why deterministic PI + gated supervisory AI is required.
- **1:20–3:20 | Plant Simulation — Scenario A (`Nominal Load Step`, Seed `2029`):** Run live (~8–10 s). Examine all 4 tabs: Waveforms & Transients, Bumpless Gain Deployment (`gain_deployment_log.csv`), Runtime Safety & Protection, and Paired Performance Diagnostics. Disclose offline simulation scope (`Real-Time Eligibility = INELIGIBLE`).
- **3:20–5:00 | Verification Intelligence:** Walk through RLS (`c_hat`), independent validation, candidate ranking, Gate 1/2/3 pipeline, 4 Certainty Gauges, Safe Region Map, and 9-case Replay Matrix (`±15%` C × 3 seeds).
- **5:00–6:15 | Plant Simulation — Scenario B (`Sensor Noise`, Seed `2029`):** Demonstrate intentional `HOLD` at Gate 2 (`gain_updates = 0`).
- **6:15–7:30 | Plant Simulation — Scenario D (`Combined Disturbances`, Seed `2032`):** Demonstrate protective `TRIPPED` state under extreme simultaneous stress and explain hardware current/power limit.
- **7:30–8:45 | Performance Analytics:** Filter All / Known / Held-out conditions across 216 runs, show paired improvement vs Startup PI (`9.62%`) and Unfiltered GP (`76.58%` fewer violations), and explain methodology disclosures (identical 91.67% safe rate, early trip truncation).
- **8:45–10:00 | Gate Ablation & Technical Report:** Present Candidate #33 (`0/9` replay, `1` trip, `8` violations), Gate 2 conservatism disclosure (`0` accepted in ablation pool), and Phase 2–6 Industrial Roadmap.
