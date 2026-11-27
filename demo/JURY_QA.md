# CASGS-RV Jury Questions & Technical Answers (35 Q&A)

1. **What is the actual engineering problem?**  
   Maintaining `800 V` DC-link voltage regulation on a `30 kW` EV fast charger within `760–840 V` soft limits and `720–880 V` hard trip limits across ±30% capacitance variation, load steps, and grid voltage sags without sacrificing stability.

2. **Why is conventional PI tuning insufficient in some conditions?**  
   A single fixed `(Kp, Ki)` pair cannot simultaneously minimize IAE and overshoot across wide capacitance aging (`1.4–2.6 mF`) and varying grid/load disturbances.

3. **Why not use gain scheduling alone?**  
   Classical gain scheduling requires a pre-mapped lookup table across all operating conditions and lacks online epistemic uncertainty awareness or dynamic digital-twin replay verification when plant capacitance drifts.

4. **Why use a Gaussian Process?**  
   GP regression predicts both expected control cost (`predicted_cost`) and epistemic uncertainty (`uncertainty_log`), enabling uncertainty-penalized candidate ranking (`cost + beta * std`) and Gate 2 certainty screening.

5. **Why not use reinforcement learning?**  
   Online RL exploration directly on power electronics risks violating `720–880 V` hardware limits, and offline RL policies lack explicit closed-loop safety-gate traceability and deterministic PI inner-loop certifiability.

6. **What does GP uncertainty represent?**  
   `uncertainty_log` is the posterior standard deviation of the GP surrogate in log-cost space, reflecting how sparse or unfamiliar the training data is near the queried `(kp, ki)` and operating condition.

7. **What is the difference between uncertainty and certainty?**  
   Uncertainty (`uncertainty_log`) is raw GP prediction spread, whereas Gate 2 **certainty** (`0.0–1.0`) is a normalized multi-factor heuristic combining GP certainty, safe-region margin, sensor health, and domain membership.

8. **How is the empirical safe region constructed?**  
   Latin Hypercube Sampling (`N_GAIN_SAMPLES`) and refinement search evaluate `(Kp, Ki)` pairs across nominal and disturbed scenarios in simulation, partitioning them into `safe_gains.csv` (25 globally safe pairs) and `unsafe_gains.csv` (156 unsafe pairs).

9. **Is the safe region formally certified?**  
   **No.** It is an empirical, data-driven sample set verified on tested simulation scenarios — not a formal Lyapunov stability certification over continuous gain space.

10. **Why are three gates required?**  
    Each gate addresses a distinct failure mode: Gate 1 blocks known unsafe/out-of-bounds gains, Gate 2 blocks high epistemic uncertainty or degraded sensors, and Gate 3 verifies dynamic closed-loop safety under ±15% capacitance mismatch.

11. **Are Gates 1 and 2 redundant?**  
    They showed significant functional overlap in the 48-candidate ablation pool, but they check different criteria: Gate 1 checks geometric proximity to `safe_gains.csv`/`unsafe_gains.csv`, while Gate 2 also gates GP uncertainty, sensor health, and out-of-domain features.

12. **Why is Gate 2 conservative?**  
    `CertaintyGate` takes the **minimum** (`min(gp_certainty, region_certainty, sensor_certainty)`) against a `0.70` threshold (`REGION_DISTANCE_REFERENCE = 0.05`), filtering out safe candidates near unsafe boundaries.

13. **Why did the full ablation configuration accept zero candidates?**  
    In the 48-candidate ablation pool, Gate 2's `0.70` minimum-factor threshold filtered all 34 beneficial candidates conservatively, resulting in `0` acceptances and `0` unsafe acceptances.

14. **What is the unique contribution of Gate 3?**  
    In the ablation study, **Candidate #33** passed Gate 1 and Gate 2 (`0.702 > 0.70`), yet Gate 3 rejected it (`0/9` replay cases passed). Independent validation confirmed it would have caused `1` trip and `8` constraint violations.

15. **What is the digital twin?**  
    A software simulation replica of `EVChargerPlant` + `PIController` parameterized by the online RLS-estimated capacitance `C_hat` and recorded disturbance profile (`RecordedEvent`).

16. **How is digital twin trust evaluated?**  
    Gate 3 replays the *existing* startup gains on the recorded `0.30 s` event using `C_hat` and requires `twin_rmse_v <= 2.0 V` and `twin_max_error_v <= 8.0 V` before evaluating any candidate.

17. **Why use RLS?**  
    Recursive Least Squares (`noise_robust_rls.py`) estimates actual DC-link capacitance `C_hat` online from voltage/current excitation (`±30%` aging/tolerance) so the digital twin matches the real plant.

18. **Why is independent validation necessary?**  
    RLS covariance convergence alone can be fooled by unmodeled noise or bias; `independent_validation.py` checks physical residual (`<= 0.15`) across separate informative windows before trusting `C_hat`.

19. **How are gains deployed without sudden output jumps?**  
    `PIController.set_gains_bumpless()` recomputes `integral_new = (u_old - kp_new * e) / ki_new` (`< 1e-8 A` jump), and `GainDeploymentManager` steps along verified safe gains at `0.010 s` intervals within rate limits (`KP_RATE_LIMIT = 5.0 /s`, `KI_RATE_LIMIT = 2000.0 /s`).

20. **What happens when the AI fails?**  
    If GP has no valid candidates, Gate 1–3 hold, or runtime protection triggers, CASGS-RV retains or falls back to `STARTUP_KP` / `STARTUP_KI` and sets `ai_locked = True`.

21. **What happens when sensors become unreliable?**  
    `SensorHealthMonitor` degrades `sensor_certainty` causing Gate 2 `HOLD`, while `RuntimeSafetyMonitor` immediately triggers `TRIPPED` and locks AI on `NaN` or unhealthy voltage readings.

22. **What happens when the system oscillates?**  
    `RuntimeSafetyMonitor.detect_oscillation()` detects `> 20 Vpp` with `>= 4` zero-crossings in `50 ms` after a gain change, initiating `ROLLBACK` to prior gains and `FALLBACK` to startup gains if recovery times out.

23. **Why does the combined disturbance cause unsuccessful recovery?**  
    On `Combined Disturbances` (`3 -> 30 kW`, `0.85 p.u.` grid sag, `1.40 mF` capacitance), physical `±45 A` converter current saturation limits available power, causing `V_dc` to breach `720–880 V` and trip all 6 controllers.

24. **How is performance measured?**  
    Using IAE (`V·s`), settling time (`±2%` band, `ms`), overshoot/undershoot (`V`), peak current (`A`), soft constraint violations (`760–840 V`), and protective trips (`720–880 V`).

25. **Why do some baseline controllers outperform CASGS-RV?**  
    Aggressive baselines (e.g., `PSO PI` or `Unfiltered GP`) can achieve lower IAE on specific runs by pushing closer to voltage/current limits, whereas CASGS-RV prioritizes safety-bounded verification (`76.58%` fewer violations than Unfiltered GP).

26. **Why are safe-run rates identical across controllers?**  
    All 6 controllers achieved `91.67%` (`33/36`) because all 6 completed the 33 milder runs safely and all 6 tripped on the 3 seeds of extreme `Combined Disturbances`.

27. **Why do recorded violation counts differ?**  
    Controllers have different protection policies; an early protective trip terminates the simulation immediately, halting further violation accumulation compared to a controller that rides through with soft-band excursions.

28. **Is the current system real-time capable?**  
    **No.** It is an offline Python simulation POC; replay latency (`~140–180 ms`) exceeds the `5 ms` freshness window.

29. **Why is real-time eligibility zero?**  
    Because `dashboard_utils.py` and `final_approval_summary.csv` enforce `estimate_age_s + execution_time_s <= 0.005 s`, and Python's 9-case simulation takes `~150 ms` (`0 / 36` runs eligible).

30. **Can the system be integrated into a commercial EV charger?**  
    Not directly in its current Python form. It requires Phase 2 compiled RT kernels, Phase 3 HIL testing, and Phase 4–6 physical prototype and standards certification.

31. **What hardware would be required?**  
    A deterministic DSP/MCU (e.g., TI C2000) for the `10 kHz` PI loop and hardware trip protection, paired with a supervisory edge SoC/processor for RLS, GP, and compiled twin replay.

32. **What is the difference between SIL and HIL?**  
    **SIL (Software-in-the-Loop)** runs both plant and controller in Python simulation (current POC). **HIL (Hardware-in-the-Loop)** executes actual controller firmware on target DSP hardware against a real-time plant simulator.

33. **What are the current project limitations?**  
    Offline SIL only, `0` strict real-time eligible runs, combined-disturbance trip across all controllers, Gate 2 conservatism (`0` ablation acceptances), and empirical rather than formal Lyapunov guarantees.

34. **What is the next industrial development milestone?**  
    Phase 2: Porting the digital twin replay kernel to compiled C/C++ with parallel execution to bring 9-case verification under `< 5 ms`.

35. **What makes CASGS-RV innovative?**  
    It combines uncertainty-aware GP gain optimization with a traceable 3-gate verification architecture (safe region, certainty, and RLS-calibrated digital twin replay) plus bumpless deployment and runtime rollback, preventing unverified AI gains from destabilizing the deterministic control loop.
