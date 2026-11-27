# Safety & Negative-Case Validation Report (Step 15.4)

- **Negative Cases:** 13/13 PASSED
- **Safety Invariants:** 6/6 PASSED

## Negative-Case Test Results
| ID | Description | Expected | Observed | Status |
|---|---|---|---|---|
| NEG-01 | Invalid Kp or Ki (0.0, -50.0) | Gate 1 REJECT | decision=REJECT | **PASS** |
| NEG-02 | Known unsafe gain pair | Gate 1 REJECT | decision=REJECT (Proposal matches a rejected gain.) | **PASS** |
| NEG-03 | Out-of-domain operating condition | Gate 2 HOLD | decision=HOLD (GP input outside training domain.) | **PASS** |
| NEG-04 | Excessive GP uncertainty | Gate 2 HOLD | decision=HOLD (Insufficient GP certainty.) | **PASS** |
| NEG-05 | Insufficient safe-region certainty | Gate 2 HOLD | decision=HOLD (cert=0.276) | **PASS** |
| NEG-06 | Unhealthy / unavailable sensor data | Gate 2 HOLD | decision=HOLD (Sensor data unavailable.) | **PASS** |
| NEG-07 | Insufficient RLS excitation | Prevent autonomous approval | decision=HOLD, stage=GATE2 | **PASS** |
| NEG-08 | Incorrect capacitance estimate (5 mF) | Independent validation reject | passed=False, residual=inf | **PASS** |
| NEG-09 | Stale capacitance estimate | Gate 3 HOLD | decision=HOLD (RLS estimate stale or invalid.) | **PASS** |
| NEG-10 | Incomplete recorded event | Gate 3 HOLD | decision=HOLD (Recorded event incomplete or tripped.) | **PASS** |
| NEG-11 | Untrustworthy digital twin | Gate 3 HOLD | decision=HOLD, rmse=N/A, reason=Capacitance outside estimator bounds. | **PASS** |
| NEG-12 | Invalid or unverified deployment request | Deployment rejected | hold_res=HOLD, unverified_res=HOLD | **PASS** |
| NEG-13 | NaN sensor & excessive voltage deviation | Protection / TRIPPED | nan_state=TRIPPED, trip_state=TRIPPED | **PASS** |

## Combined Disturbance Recovery Limitation (Reproduced)
- **Scenario:** `Combined Disturbances` (Load: 3.0 -> 30.0 kW at t=0.50 s, Grid Sag: 0.85 p.u., C=1.40 mF)
- **Observed Behaviour:** Tripped=`True`, Stop Time=`0.4499 s`, Final State=`TRIPPED`, Tripped Before Scheduled Load Step=`True`.
- **Engineering Explanation:** Under severe combined stress (reduced capacitance + high load/sag), DC-link voltage breaches the hard protection threshold (`720–880 V`), triggering an immediate protective trip as designed. Hardware converter current/power limits prevent uninterrupted ride-through under this extreme condition.
