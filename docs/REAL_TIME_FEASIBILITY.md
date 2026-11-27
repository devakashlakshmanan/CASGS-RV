# CASGS-RV Real-Time Feasibility Analysis

## 1. Current Measured Latency vs. Freshness Requirements

| Parameter | Configured / Measured Value | Reference |
|---|---|---|
| Inner PI Control Loop Period (`DT`) | `0.1 ms` (`10 kHz`) | `config.py` |
| Current-Loop Time Constant (`TAU`) | `1.0 ms` | `config.py` |
| RLS Capacitance Estimation Window (`RLS_WINDOW_S`) | `5.0 ms` | `config.py` |
| Conservative Freshness Limit | `5.0 ms` (`0.005 s`) | `dashboard_utils.py` |
| Gate 3 Replay Verification Latency | `~140–180 ms` (Python, 9 cases × 0.30 s) | `final_approval_summary.csv` |
| Strict Real-Time Eligible Runs | `0 / 36` benchmark runs | `final_key_metrics.csv` |

### Why Current Offline Approval Does Not Satisfy Real-Time Deployment
In the current Python proof of concept, evaluating Gate 3 (9 dynamic digital twin replay trajectories of `0.30 s` each at `DT = 0.0001 s` = 27,000 Euler steps) takes approximately **140–180 ms** per candidate, and total autonomous pipeline latency can exceed **0.15–3.0 s**. Because `estimate_age_s + execution_time_s > 0.005 s`, the capacitance estimate used to parameterize the twin is older than the strict 5 ms freshness budget by the time verification completes.

**Integrity Policy:** Freshness thresholds are **not** relaxed to artificially report real-time eligibility. All current approvals are explicitly classified as **offline simulation approvals**.

---

## 2. Future Engineering Options for Real-Time Feasibility
*(Proposed engineering options requiring future Phase 2 validation)*

1. **Compiled Simulation Kernels:** Porting `simulation.py` and `gate3.py` from pure Python loops to C/C++, Rust, or Cython can reduce 27,000 Euler steps from ~150 ms to `< 1–2 ms`.
2. **Parallel Replay Execution:** Evaluating the 9 robustness cases (`3 capacitance factors × 3 seeds`) concurrently across multi-core supervisory threads.
3. **Asynchronous Supervisory Verification + Freshness Revalidation:** Running Gate 3 asynchronously on a supervisory SoC, followed by a fast (`< 0.5 ms`) deployment-time check confirming `|C_hat(t_deploy) - C_hat(t_verify)| < tol` before initiating `GainDeploymentManager`.
4. **Reduced-Order / Adaptive-Step Twin:** Using analytical or larger-step trapezoidal integration for supervisory replay screening where numerical stability holds.
5. **Candidate Pre-Screening:** Evaluating Gate 1 and Gate 2 before Gate 3 (already implemented) and capping `REPLAY_MAX_CANDIDATES` to avoid wasted replay cycles.
