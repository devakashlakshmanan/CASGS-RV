# CASGS-RV Final POC Performance Report

Certainty-Aware Replay-Verified Safe Gain Tuning

EV Charger DC-Link Control

Offline Python Simulation


## 1. Executive Summary

The proposed architecture combines Gaussian Process gain recommendation, empirical safe-region verification, certainty assessment, digital twin replay and controlled gain deployment.

| metric | value |
| --- | --- |
| Total benchmark runs | 216 |
| CASGS-RV safe run rate (%) | 91.67 |
| CASGS-RV protective trips | 3 |
| Constraint violation reduction vs GP (%) | 76.58 |
| Worst voltage deviation reduction vs GP (%) | 50.6 |
| Paired IAE reduction vs Startup PI (%) | 9.618 |
| Genuine approval scenarios | 3 |
| Successful pre-event deployments | 9 |
| Approved deployment tests passed | 9 |
| Real-time eligible runs | 0 |
| Ablation candidate tests | 48 |


## 2. Comparative Controller Benchmark

| method | safe_run_rate_pct | trip_count | total_constraint_violations | mean_iae_completed | mean_settling_ms | worst_voltage_deviation_v |
| --- | --- | --- | --- | --- | --- | --- |
| Manual PI | 91.67 | 1 | 80 | 0.2395 | 2.809 | 80.58 |
| Verified Startup PI | 91.67 | 3 | 37 | 0.1752 | 2.155 | 40.59 |
| Gain-Scheduled PI | 91.67 | 2 | 126 | 0.1389 | 0.6559 | 82.32 |
| PSO PI | 91.67 | 2 | 147 | 0.1914 | 1.918 | 82.74 |
| Unfiltered GP | 91.67 | 2 | 158 | 0.149 | 0.6824 | 82.17 |
| CASGS-RV | 91.67 | 3 | 37 | 0.1561 | 2.027 | 40.59 |

Performance means are calculated from completed runs. Safety statistics include all runs.


## 3. Known Operating Conditions

| method | total_runs | completed_runs | safe_runs | safe_run_rate_pct | trip_count | total_constraint_violations | mean_iae_completed | mean_settling_ms | mean_overshoot_v | mean_undershoot_v | worst_voltage_deviation_v | peak_current_a | unsettled_completed_runs | total_gain_updates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Manual PI | 27 | 26 | 24 | 88.89 | 1 | 80 | 0.2859 | 3.758 | 6.286 | 18.56 | 80.58 | 45 | 0 | 0 |
| Verified Startup PI | 27 | 24 | 24 | 88.89 | 3 | 37 | 0.1909 | 2.938 | 3.079 | 10.59 | 40.59 | 44.5 | 0 | 0 |
| Gain-Scheduled PI | 27 | 25 | 24 | 88.89 | 2 | 126 | 0.1562 | 0.868 | 2.167 | 11.31 | 82.32 | 45 | 0 | 0 |
| PSO PI | 27 | 25 | 24 | 88.89 | 2 | 147 | 0.227 | 2.584 | 3.416 | 12.72 | 82.74 | 45 | 0 | 0 |
| Unfiltered GP | 27 | 25 | 24 | 88.89 | 2 | 158 | 0.1559 | 0.904 | 2.12 | 10.07 | 82.17 | 44.99 | 0 | 0 |
| CASGS-RV | 27 | 24 | 24 | 88.89 | 3 | 37 | 0.1646 | 2.763 | 2.956 | 10.46 | 40.59 | 44.5 | 0 | 36 |


## 4. Held-Out Operating Conditions

| method | total_runs | completed_runs | safe_runs | safe_run_rate_pct | trip_count | total_constraint_violations | mean_iae_completed | mean_settling_ms | mean_overshoot_v | mean_undershoot_v | worst_voltage_deviation_v | peak_current_a | unsettled_completed_runs | total_gain_updates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Manual PI | 9 | 9 | 9 | 100 | 0 | 0 | 0.1055 | 0.06667 | 3.931 | 14.46 | 23.11 | 41.71 | 0 | 0 |
| Verified Startup PI | 9 | 9 | 9 | 100 | 0 | 0 | 0.1333 | 0.06667 | 0.1966 | 11.43 | 18.74 | 39.14 | 0 | 0 |
| Gain-Scheduled PI | 9 | 9 | 9 | 100 | 0 | 0 | 0.09074 | 0.06667 | 0.7886 | 12.41 | 18.62 | 39.76 | 0 | 0 |
| PSO PI | 9 | 9 | 9 | 100 | 0 | 0 | 0.09272 | 0.06667 | 0.2361 | 11.26 | 18.57 | 39.99 | 0 | 0 |
| Unfiltered GP | 9 | 9 | 9 | 100 | 0 | 0 | 0.1296 | 0.06667 | 1.122 | 14.16 | 22.01 | 35.95 | 0 | 0 |
| CASGS-RV | 9 | 9 | 9 | 100 | 0 | 0 | 0.1333 | 0.06667 | 0.1966 | 11.43 | 18.74 | 39.14 | 0 | 0 |


## 5. Paired Performance Improvements

| baseline | metric | total_pairs | both_completed_pairs | valid_metric_pairs | mean_improvement_pct | median_improvement_pct | baseline_only_trips | casgs_only_trips |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Manual PI | iae | 36 | 33 | 30 | -20 | -17.16 | 0 | 2 |
| Manual PI | settling_time_ms | 36 | 33 | 21 | 18.24 | 24.71 | 0 | 2 |
| Manual PI | overshoot_v | 36 | 33 | 30 | 81.54 | 98 | 0 | 2 |
| Manual PI | undershoot_v | 36 | 33 | 30 | 29.81 | 22.49 | 0 | 2 |
| Manual PI | max_deviation_v | 36 | 33 | 30 | 22.4 | 22.49 | 0 | 2 |
| Manual PI | peak_current_a | 36 | 33 | 33 | 4.084 | 3.868 | 0 | 2 |
| Verified Startup PI | iae | 36 | 33 | 30 | 9.618 | 0 | 0 | 0 |
| Verified Startup PI | settling_time_ms | 36 | 33 | 21 | 3.779 | 0 | 0 | 0 |
| Verified Startup PI | overshoot_v | 36 | 33 | 15 | 0.8489 | 0 | 0 | 0 |
| Verified Startup PI | undershoot_v | 36 | 33 | 27 | 0.8761 | 0 | 0 | 0 |
| Verified Startup PI | max_deviation_v | 36 | 33 | 30 | 1.213 | 0 | 0 | 0 |
| Verified Startup PI | peak_current_a | 36 | 33 | 33 | -0.2153 | 0 | 0 | 0 |
| Gain-Scheduled PI | iae | 36 | 33 | 30 | -144.5 | -117.1 | 0 | 1 |
| Gain-Scheduled PI | settling_time_ms | 36 | 33 | 15 | -28.13 | 0 | 0 | 1 |
| Gain-Scheduled PI | overshoot_v | 36 | 33 | 24 | 46.18 | 56.98 | 0 | 1 |
| Gain-Scheduled PI | undershoot_v | 36 | 33 | 30 | 2.279 | 4.104 | 0 | 1 |
| Gain-Scheduled PI | max_deviation_v | 36 | 33 | 30 | -11.83 | -14.89 | 0 | 1 |
| Gain-Scheduled PI | peak_current_a | 36 | 33 | 33 | 1.753 | 1.725 | 0 | 1 |
| PSO PI | iae | 36 | 33 | 30 | -19.81 | -27.98 | 0 | 1 |
| PSO PI | settling_time_ms | 36 | 33 | 21 | -1.315 | 0 | 0 | 1 |
| PSO PI | overshoot_v | 36 | 33 | 15 | 16.46 | 4.855 | 0 | 1 |
| PSO PI | undershoot_v | 36 | 33 | 27 | -0.7056 | -1.085 | 0 | 1 |
| PSO PI | max_deviation_v | 36 | 33 | 30 | -0.3982 | -0.9546 | 0 | 1 |
| PSO PI | peak_current_a | 36 | 33 | 33 | 1.291 | 0.9285 | 0 | 1 |
| Unfiltered GP | iae | 36 | 33 | 30 | -125.9 | -114.1 | 0 | 1 |
| Unfiltered GP | settling_time_ms | 36 | 33 | 15 | -25.16 | 0 | 0 | 1 |
| Unfiltered GP | overshoot_v | 36 | 33 | 24 | 42.99 | 66.36 | 0 | 1 |
| Unfiltered GP | undershoot_v | 36 | 33 | 30 | 6.148 | 10.89 | 0 | 1 |
| Unfiltered GP | max_deviation_v | 36 | 33 | 30 | -7.966 | -8.952 | 0 | 1 |
| Unfiltered GP | peak_current_a | 36 | 33 | 33 | 0.955 | 0.8931 | 0 | 1 |

Positive percentages indicate a reduction in the corresponding metric.


## 6. Genuine Autonomous Approval

| scenario | decision | stage | reason |
| --- | --- | --- | --- |
| Nominal Load Step | APPROVE | APPROVED | Twin trusted and all robustness cases passed. |
| Full Load Increase | APPROVE | APPROVED | Twin trusted and all robustness cases passed. |
| Full Load Decrease | APPROVE | APPROVED | Twin trusted and all robustness cases passed. |
| Grid Voltage Dip | HOLD | GATE2 | Insufficient Region certainty. |
| Sensor Noise | HOLD | GATE2 | Insufficient Region certainty. |
| Sensor Delay | HOLD | GATE2 | Insufficient Region certainty. |
| Capacitance -30% | HOLD | INDEPENDENT_VALIDATION | Insufficient independent excitation. |
| Capacitance +30% | HOLD | GP | No in-domain AI candidates. |
| Combined Disturbances | HOLD | GP | No in-domain AI candidates. |


## 7. End-to-End Deployment

| Metric | Value |
| --- | --- |
| total_paired_tests | 27 |
| genuine_approval_scenarios | 3 |
| approved_test_runs | 9 |
| successful_pre_event_deployments | 9 |
| approved_deployment_tests_passed | 9 |
| hold_test_runs | 18 |
| hold_without_gain_changes | 18 |
| baseline_safe_runs | 24 |
| adaptive_safe_runs | 24 |
| baseline_trips | 3 |
| adaptive_trips | 3 |
| baseline_violations | 24 |
| adaptive_violations | 24 |
| total_gain_updates | 36 |
| maximum_output_jump_a | 7.105e-15 |
| real_time_eligible_runs | 0 |

| group | metric | valid_pairs | mean_improvement_pct | median_improvement_pct |
| --- | --- | --- | --- | --- |
| All scenarios | iae | 21 | 13.74 | 0 |
| All scenarios | settling_time_ms | 15 | 5.291 | 0 |
| All scenarios | overshoot_v | 9 | 1.415 | 0 |
| All scenarios | undershoot_v | 18 | 1.314 | 0 |
| All scenarios | max_deviation_v | 21 | 1.733 | 0 |
| All scenarios | peak_current_a | 24 | -0.2961 | 0 |
| Successfully deployed | iae | 9 | 32.06 | 34.39 |
| Successfully deployed | settling_time_ms | 6 | 13.23 | 13.23 |
| Successfully deployed | overshoot_v | 3 | 4.245 | 4.245 |
| Successfully deployed | undershoot_v | 6 | 3.943 | 3.943 |
| Successfully deployed | max_deviation_v | 9 | 4.043 | 4.245 |
| Successfully deployed | peak_current_a | 9 | -0.7895 | -0.307 |
| HOLD scenarios | iae | 12 | 0 | 0 |
| HOLD scenarios | settling_time_ms | 9 | 0 | 0 |
| HOLD scenarios | overshoot_v | 6 | 0 | 0 |
| HOLD scenarios | undershoot_v | 12 | 0 | 0 |
| HOLD scenarios | max_deviation_v | 12 | 0 | 0 |
| HOLD scenarios | peak_current_a | 15 | 0 | 0 |


## 8. Individual Gate Ablation

| configuration | total_candidates | accepted_candidates | rejected_candidates | acceptance_rate_pct | unsafe_acceptances | unsafe_acceptance_rate_pct | beneficial_acceptances | beneficial_rejections | accepted_candidate_trips | accepted_candidate_violations | mean_accepted_iae_improvement_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Full CASGS-RV | 48 | 0 | 48 | 0 | 0 | N/A | 0 | 34 | 0 | 0 | N/A |
| Without Gate 1 | 48 | 0 | 48 | 0 | 0 | N/A | 0 | 34 | 0 | 0 | N/A |
| Without Gate 2 | 48 | 9 | 39 | 18.75 | 0 | 0 | 9 | 25 | 0 | 0 | 26.26 |
| Without Gate 3 | 48 | 1 | 47 | 2.083 | 1 | 100 | 0 | 34 | 1 | 8 | -17.69 |
| Without All Gates | 48 | 48 | 0 | 100 | 4 | 8.333 | 34 | 0 | 2 | 32 | 38.05 |

The ablation uses a common candidate pool and independent fixed-gain simulation validation. It does not represent actual autonomous gain deployment.


## 9. Individual Gate Contributions

| removed_gate | additional_acceptances | additional_unsafe_acceptances | additional_beneficial_acceptances | additional_validation_trips | additional_constraint_violations |
| --- | --- | --- | --- | --- | --- |
| Gate 1 | 0 | 0 | 0 | 0 | 0 |
| Gate 2 | 9 | 0 | 9 | 0 | 0 |
| Gate 3 | 1 | 1 | 0 | 1 | 8 |

Additional acceptances measure the marginal effect of removing one gate while retaining the other two. Gate effects may overlap.


## 10. Technical Interpretation

CASGS-RV recorded 37 constraint violation events compared with 158 for Unfiltered GP and 37 for Verified Startup PI.

The mean paired IAE reduction relative to Verified Startup PI was 9.62%.

The comparison with Verified Startup PI provides a more direct assessment of the benefit of AI adaptation because both controllers use the same startup gains and supervisory protection.

The comparative benchmark does not by itself isolate the contribution of each gate.


## 11. Limitations

- Simulation-only validation.
- No hardware or HIL validation.
- No formal stability guarantee.
- Real-time replay freshness remains unresolved.
- Approval and deployment use separate simulations.
- Combined disturbance recovery remains a limitation.
- Controller protection policies differ.
- Early trips affect recorded violation counts.
- Noise-free seed repetitions are deterministic.
- Ablation uses known simulated capacitance.
- Ablation bypasses upstream gate dependencies for diagnostic purposes only.
- Ablation disables Gate 1 projection to preserve identical candidate gains.
- Sensor diagnostics are partly assumed.
- The independent validation criterion uses IAE rather than the full replay objective.
- Gate ablation does not establish hardware safety.


## 12. Conclusion

The POC demonstrates the feasibility of AI-assisted PI gain recommendation, certainty-aware verification and controlled gain deployment in offline simulation.

The results should be interpreted as empirical evidence of the proposed architecture, rather than proof of universal controller superiority or real-time deployment readiness.
