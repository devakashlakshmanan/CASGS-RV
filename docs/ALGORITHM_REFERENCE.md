# CASGS-RV Algorithm Reference

All equations and thresholds below are derived directly from `config.py`, `plant.py`, `controller.py`, `gate1.py`, `gate2.py`, `gate3.py`, `rls_estimator.py`, `gain_deployment.py`, and `runtime_monitor.py`.

---

## 1. Plant Dynamics (`plant.py`)
State vector: $x = [V_{dc}, I]^T$, where $V_{dc}$ is DC-link voltage (V) and $I$ is converter current (A):
$$\frac{dV_{dc}}{dt} = \frac{I - I_{load}}{C}, \quad I_{load} = \frac{P_{load}}{\max(V_{dc}, 100.0)}$$
$$\frac{dI}{dt} = \frac{I_{ref} - I}{\tau}$$
with nominal $C = 2.0\text{ mF}$ and $\tau = 1.0\text{ ms}$, integrated via explicit Euler at `DT = 0.0001 s`.

## 2. PI Control & Bumpless Transfer (`controller.py`)
Discrete-time PI control with error $e_k = V_{ref} - V_{meas,k}$ ($V_{ref} = 800\text{ V}$):
$$u_k = \text{clip}\left(K_p e_k + K_i \cdot \text{integral}_k,\; -I_{max},\; I_{max}\right), \quad I_{max} = 45\text{ A}$$
Anti-windup freezes/clamps integrator updates when saturated in the direction of error.  
**Bumpless gain transition** (`set_gains_bumpless`):
$$\text{integral}_{new} = \frac{u_{old} - K_{p,new} e_k}{K_{i,new}}$$
enforcing $|u_{new} - u_{old}| \le \text{BUMPLESS\_TOL\_A} = 10^{-8}\text{ A}$ and bounds $K_p \in [0.1, 3.0]$, $K_i \in [25.0, 1000.0]$.

## 3. Gaussian Process Surrogate & Candidate Ranking (`gp_model.py`, `candidate_selection.py`)
- Input vector: `13` features (`GP_FEATURES` in `config.py`: `kp`, `ki`, load levels, `grid_sag_pu`, `noise_std_v`, `sensor_delay_s`, `capacitance_f`, timing, `duration_s`).
- Output: predicted log-cost mean $\mu$ and epistemic standard deviation $\sigma$ (`uncertainty_log`).
- Domain check: `out_of_domain = True` if any feature falls outside `[feature_min, feature_max]` recorded from training data.
- Ranking acquisition: `predicted_cost + GP_BETA * uncertainty_log` (`GP_BETA = 1.0`), selecting top `TOP_CANDIDATES = 5` from verified safe gains.

## 4. Three-Gate Verification Pipeline

### Gate 1 — Empirical Safe Region (`gate1.py`)
1. Verify finite gains within `[KP_MIN, KP_MAX] × [KI_MIN, KI_MAX]`.
2. Reject if `(kp, ki)` matches any entry in `unsafe_gains.csv` within `GATE1_MATCH_TOL = 1e-8`.
3. Accept directly if matching `safe_gains.csv` within `GATE1_MATCH_TOL`.
4. Otherwise, if `GATE1_ALLOW_PROJECTION = True`, compute normalized Euclidean distance to nearest safe gain; accept (with projection) if distance $\le \text{GATE1\_MAX\_PROJECTION\_DISTANCE} = 0.05$, else `REJECT`.

### Gate 2 — Certainty Assessment (`gate2.py`)
Evaluates four heuristic certainty factors:
- `gp_certainty = max(0, 1 - uncertainty_log / GP_UNCERTAINTY_REFERENCE)` (`0.50`)
- `region_certainty = min(1, unsafe_distance / REGION_DISTANCE_REFERENCE)` (`0.05`)
- `sensor_certainty` from `SensorHealthMonitor` (noise, delay, freshness, consistency)
- Domain factor (`0.0` if `out_of_domain` else `1.0`)
- `overall_certainty = min(gp_certainty, region_certainty, sensor_certainty)` (0 if out-of-domain or invalid Gate 1).
- Decision: `PASS` if `overall_certainty >= GATE2_CERTAINTY_THRESHOLD (0.70)`, else `HOLD`.

### Gate 3 — Robust Digital Twin Replay (`gate3.py`)
1. Check `Gate2Result.passed`, `RecordedEvent.complete and not tripped`, `rls_converged`, and `estimate_age_s <= RLS_MAX_ESTIMATE_AGE_S (0.25 s)`.
2. **Twin Trust Check:** Replay existing startup gains on recorded event with `C_hat`; require `twin_rmse_v <= 2.0 V` and `twin_max_error_v <= 8.0 V`.
3. **9-Case Robust Replay:** Simulate both baseline and candidate across $C \in \{0.85\hat{C}, 1.00\hat{C}, 1.15\hat{C}\}$ (`REPLAY_C_VARIATION = 0.15`) and `REPLAY_NOISE_SEEDS = [42, 123, 456]`.
4. Require 9/9 safe runs with zero constraint violations and `worst_improvement_pct >= REPLAY_MIN_IMPROVEMENT_PCT (1.0%)` to issue `APPROVE`; otherwise `HOLD`.

## 5. RLS Estimation & Independent Validation (`noise_robust_rls.py`, `independent_validation.py`)
- Causal moving average over `RLS_FILTER_WINDOW_S = 0.001 s` suppresses measurement noise before normalized RLS updates ($\lambda = 0.995$, `RLS_C_MIN = 1.0 mF`, `RLS_C_MAX = 3.0 mF`).
- Requires minimum voltage excitation `RLS_MIN_DELTA_V = 2.0 V` per window (`RLS_WINDOW_S = 0.005 s`), `RLS_MIN_UPDATES >= 3`, covariance $\le 0.10$, and stability within `3%` over last 3 updates.
- Independent validation checks normalized physical residual $\le 0.15$ across at least `RLS_INDEPENDENT_MIN_WINDOWS = 2` informative windows.

## 6. Deployment & Runtime Protection (`gain_deployment.py`, `runtime_monitor.py`)
- **Deployment:** Shortest verified transition path in `safe_gains.csv`, updated at `0.010 s` intervals respecting `KP_RATE_LIMIT = 5.0 /s`, `KI_RATE_LIMIT = 2000.0 /s`, only when $|V_{ref} - V_{meas}| \le 16.0\text{ V}$ for `0.020 s`.
- **Runtime Protection:** Immediate `TRIPPED` + AI lock if $V_{dc} \notin [720, 880]\text{ V}$ or sensor NaN; `ROLLBACK` → `FALLBACK` (`STARTUP_KP, STARTUP_KI`) on persistent soft violations (`> 5 ms` outside `[760, 840] V`) or oscillation (`> 20 Vpp` and $\ge 4$ zero-crossings in `50 ms`).
