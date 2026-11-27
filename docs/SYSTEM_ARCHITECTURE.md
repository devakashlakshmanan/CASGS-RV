# CASGS-RV System Architecture

## 1. High-Level Control & Verification Architecture

CASGS-RV decouples high-speed deterministic closed-loop regulation from slower supervisory AI optimization and multi-gate safety verification.

```mermaid
flowchart TD
    Plant["EV Charger Plant\n(30 kW, 800 V DC-Link, C0=2 mF)"] -->|V_dc, I_load| Sensor["Telemetry & Sensor Health"]
    Sensor -->|Closed-Loop Feedback| PI["Deterministic PI Controller\n(DT = 0.1 ms, I_max = ±45 A)"]
    PI -->|I_ref| Plant

    Sensor -->|Windowed Measurements| RLS["Noise-Robust RLS Estimator\n(C_hat)"]
    RLS -->|C_hat| IV["Independent Validation\n(Residual <= 0.15)"]
    Sensor -->|Operating Features| GP["GP Cost Model\n(Shortlists Top 5 Candidates)"]

    GP -->|Proposed Kp, Ki| G1["Gate 1: Empirical Safe Region\n(Bounds, Safe/Unsafe Check, Projection)"]
    G1 -->|ACCEPT| G2["Gate 2: Certainty Assessment\n(GP, Region, Sensor, OOD >= 0.70)"]
    G2 -->|PASS| G3["Gate 3: Robust Twin Replay\n(Trust RMSE <= 2V, 9-Case Replay)"]
    IV -->|Validated C_hat| G3

    G3 -->|APPROVE| Deploy["GainDeploymentManager\n(Rate-Limited, Bumpless Path)"]
    G3 -->|HOLD| Hold["Retain Startup PI Gains"]
    Deploy -->|Stepwise Kp, Ki| PI

    Sensor -->|Real-Time V_dc, I| Mon["RuntimeSafetyMonitor\n(Trip, Oscillation, Rollback, Fallback)"]
    Mon -->|Cancel / Recover / Trip| Deploy
```

## 2. Module Interactions & Data Flow

| Module | Responsibility | Key Inputs | Key Outputs |
|---|---|---|---|
| `plant.py` (`EVChargerPlant`) | DC-link capacitor & inner current-loop ODEs | `state=[V_dc, I]`, `i_ref`, `p_load` | `[dV/dt, dI/dt]` |
| `controller.py` (`PIController`) | Discrete-time PI with saturation, anti-windup, bumpless transfer | `measured_voltage`, `new_kp`, `new_ki` | `i_ref` (`±45 A`), `output_jump_a` |
| `noise_robust_rls.py` | Causal moving-average filtering + normalized RLS capacitance estimation | Simulation trajectory `result` | `CapacitanceRLS` (`c_hat`, `converged`), `estimate_age_s` |
| `independent_validation.py` | Secondary residual check over informative windows | `result`, `estimated_capacitance` | `IndependentValidationResult` (`passed`, `normalized_residual`) |
| `gp_model.py` & `candidate_selection.py` | Surrogate cost prediction & epistemic uncertainty ranking | 13 `GP_FEATURES`, `safe_gains.csv` | Top-N candidate `(Kp, Ki)` DataFrame |
| `gate1.py` (`SafeGainGate`) | Gain bounds, exact match, unsafe check, bounded projection | `kp`, `ki`, `safe_gains.csv`, `unsafe_gains.csv` | `Gate1Result` (`ACCEPT` / `REJECT`) |
| `gate2.py` (`CertaintyGate`) | Multi-factor heuristic certainty scoring | `Gate1Result`, `uncertainty_log`, `SensorStatus`, `out_of_domain` | `Gate2Result` (`PASS` / `HOLD`) |
| `gate3.py` (`ReplayVerificationGate`) | Event integrity, twin trust, 9-case robustness replay | `RecordedEvent`, `Gate2Result`, `C_hat`, `age_s` | `Gate3Result` (`APPROVE` / `HOLD`) |
| `autonomous_approval.py` | Orchestrates RLS → IV → GP → Gate 1 → Gate 2 → Gate 3 | `DisturbanceScenario` (0.30 s observation) | Approval dict + `Gate3Result` |
| `gain_deployment.py` | Verified path search, rate-limited stepwise bumpless updates | `Gate3Result`, `measured_voltage` | `QUEUED` / `HOLD` / `NO_CHANGE` |
| `runtime_monitor.py` | Hard trip, soft persistence, oscillation detection, rollback, fallback | `voltage`, `current`, `measured_voltage` | `NORMAL`, `ROLLBACK`, `FALLBACK`, `TRIPPED` |
| `protected_simulation.py` | Closed-loop simulation combining plant, PI, deployment & monitor | `DisturbanceScenario`, `Gate3Result` | Full trajectory & audit logs |
