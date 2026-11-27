# CASGS-RV Known Scientific & Engineering Limitations

This document discloses all known unresolved limitations of the current CASGS-RV proof of concept.

1. **Offline Software Simulation Only:** Evaluated exclusively in Python numerical simulation (`DT = 0.0001 s`, Euler integration). No Hardware-in-the-Loop (HIL) or physical EV charger hardware validation has been conducted.
2. **Real-Time Freshness Ineligibility:** Gate 3's 9-case digital twin replay requires `~140–180 ms` in Python, exceeding the `5 ms` conservative RLS estimate freshness window. As a result, `0 / 36` benchmark runs satisfy strict real-time deployment authorization.
3. **Combined-Disturbance Recovery Limitation:** Under severe simultaneous stress (`Combined Disturbances`: `3 -> 30 kW` load step, `0.85 p.u.` grid sag, `1.40 mF` capacitance), all six benchmark controllers — including CASGS-RV — breach the `720–880 V` hard trip threshold due to physical converter current/power limits (`I_max = 45 A`).
4. **Identical Overall Safe-Run Rate Across Benchmark Controllers:** All six evaluated controllers recorded an identical `91.67%` (`33/36`) safe-run rate because all tripped on the 3 seeds of `Combined Disturbances`.
5. **Protection Policy Differences & Truncated Trajectories:** Controllers differ in protection policies; early protective trips terminate monitoring early, reducing recorded violation counts, and completed-run mean metrics exclude tripped trajectories.
6. **Conservative Gate 2 & Ablation Zero-Acceptance:** Gate 2's multi-factor certainty is a heuristic screening metric (not a calibrated probability of stability). In the 48-candidate ablation pool, Full CASGS-RV accepted `0` candidates due to Gate 2 conservatism and functional overlap with Gate 1. Zero unsafe acceptances out of zero total acceptances does **not** prove a universal zero unsafe-acceptance rate.
7. **No Universal Superiority:** CASGS-RV prioritizes safety-bounded tuning and does not outperform every baseline controller on every individual metric.
8. **No Formal Stability Proof:** Empirical safe regions (`safe_gains.csv`) are data-driven sample sets, not formal Lyapunov stability certifications for continuous gain spaces.
9. **Simulated Sensor & Scenario Metadata:** Certain scenario parameters (e.g., noise standard deviation, delay metadata) are provided by the simulation harness rather than inferred purely from raw physical ADC streams.
