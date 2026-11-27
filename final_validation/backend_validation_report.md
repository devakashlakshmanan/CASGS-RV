# Backend Regression Validation Report (Step 15.3)

- **Total Tests:** 29
- **Passed:** 29
- **Failed:** 0
- **Not Tested:** 0
- **Total Execution Time:** 35.9301 s
- **Overall Status:** **PASS**

| ID | Module | Description | Observed | Time (s) | Status |
|---|---|---|---|---|---|
| PLT-01 | Plant/PI | Nominal plant equilibrium | dv=0.00e+00, di=0.00e+00 | 0.034 | **PASS** |
| PLT-02 | Plant/PI | Current saturation and anti-windup | u_sat=45.00 A, u_recover=-10.25 A | 0.016 | **PASS** |
| PLT-03 | Plant/PI | Bumpless gain transfer | jump=0.00e+00 A | 0.000 | **PASS** |
| PLT-04 | Plant/PI | Nominal closed-loop simulation | final_V=800.00 V, tripped=False | 0.352 | **PASS** |
| PLT-05 | Plant/PI | Hard trip early termination | tripped=True, t_stop=0.0260 s < 0.2 s | 0.044 | **PASS** |
| GP-01 | GP Recommendation | Feature construction & ordering | All 13 GP_FEATURES present | 0.000 | **PASS** |
| GP-02 | GP Recommendation | Model prediction & uncertainty | cost=0.4545, unc=0.6454 | 0.073 | **PASS** |
| GP-03 | GP Recommendation | Candidate ranking (top 5) | returned=5 candidates, top Kp=1.803 | 0.647 | **PASS** |
| GP-04 | GP Recommendation | Out-of-domain detection | out_of_domain=True | 0.020 | **PASS** |
| GP-05 | GP Recommendation | Invalid/NaN input handling | Rejected incomplete/NaN input cleanly | 0.054 | **PASS** |
| G1-01 | Gate 1 | Accept empirically verified gain | decision=ACCEPT, reason=Gain matches verified reference. | 0.012 | **PASS** |
| G1-02 | Gate 1 | Reject known unsafe gain sample | decision=REJECT, reason=Proposal matches a rejected gain. | 0.001 | **PASS** |
| G1-03 | Gate 1 | Reject invalid negative gain | decision=REJECT, reason=Proposed gains outside search bounds. | 0.000 | **PASS** |
| G2-01 | Gate 2 | Pass high-certainty safe candidate | decision=PASS, certainty=0.800 | 0.020 | **PASS** |
| G2-02 | Gate 2 | Hold on excessive GP uncertainty | decision=HOLD, reason=Insufficient GP certainty. | 0.000 | **PASS** |
| G3-01 | Gate 3 | Robust twin replay evaluation | decision=APPROVE, passed_cases=9/9, rmse=0.0000V | 3.959 | **PASS** |
| RLS-01 | Estimation/IV | Nominal RLS capacitance estimation | c_hat=2.004 mF, converged=True, age=0.0605 s | 0.124 | **PASS** |
| RLS-02 | Estimation/IV | Insufficient excitation rejection | converged=False, updates=0 | 0.249 | **PASS** |
| RLS-03 | Estimation/IV | Independent validation pass on accurate C_hat | passed=True, residual=0.00793 | 0.419 | **PASS** |
| RLS-04 | Estimation/IV | Independent validation reject inaccurate C_hat | passed=False, residual=inf | 0.126 | **PASS** |
| DEP-01 | Gain Deployment | Reject HOLD Gate3 deployment request | decision=HOLD, state=IDLE | 0.019 | **PASS** |
| DEP-02 | Gain Deployment | Rate-limited bumpless deployment | final=(1.883,144.5), max_jump=0.00e+00 A | 0.018 | **PASS** |
| DEP-03 | Gain Deployment | Deployment cancellation | state=HOLD | 0.008 | **PASS** |
| MON-01 | Runtime Protection | Normal steady-state operation | state=NORMAL, tripped=False | 0.018 | **PASS** |
| MON-02 | Runtime Protection | Hard overvoltage trip | state=TRIPPED, tripped=True, ai_locked=True | 0.006 | **PASS** |
| MON-03 | Runtime Protection | NaN sensor measurement handling | state=TRIPPED, tripped=True, ai_locked=True | 0.006 | **PASS** |
| MON-04 | Runtime Protection | Oscillation detection & rollback | state=TRIPPED, ai_locked=True | 0.034 | **PASS** |
| E2E-01 | End-to-End | Integrated Nominal Load Step pipeline | decision=APPROVE, gain_updates=4, iae_imp=34.39%, rt_eligible=False | 18.689 | **PASS** |
| E2E-02 | End-to-End | Upstream HOLD prevents gain deployment | scenario=Sensor Noise, decision=HOLD, stage=GATE2, gain_updates=0 | 10.982 | **PASS** |
