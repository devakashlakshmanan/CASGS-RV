# CASGS-RV Data Dictionary (`results/refined/`)

## 1. `final_benchmark/final_benchmark_results.csv` (216 rows)
- **Population:** 6 controllers × 12 scenarios (`Known` + `Held-out`) × 3 seeds (`2032, 2033, 2034`).
- **Key Columns:**
  - `method`: Controller name (`Manual PI`, `Verified Startup PI`, `Gain-Scheduled PI`, `PSO PI`, `Unfiltered GP`, `CASGS-RV`).
  - `scenario`, `category` (`known`/`held-out`), `seed`: Scenario identifier and noise seed.
  - `kp`, `ki`, `final_kp`, `final_ki`: Initial and final active PI gains.
  - `iae` (`V·s`): Integral Absolute Error $\int |V_{ref} - V_{dc}| dt$.
  - `overshoot_v`, `undershoot_v`, `max_deviation_v` (`V`): Peak voltage excursions from 800 V.
  - `peak_current_a` (`A`): Maximum absolute converter current.
  - `settling_time_ms` (`ms`): Time to settle within ±2% (`784–816 V`). `NaN` if unsettled or tripped.
  - `constraint_violations`: Count of soft-band (`760–840 V`) or current (`±45 A`) violation events.
  - `tripped` (`bool`), `safe` (`bool`): Hard protection trip status (`720–880 V`) and safe completion flag.
  - `gain_updates`: Count of bumpless gain transition steps applied.
  - `final_safety_state`: `NORMAL`, `ROLLBACK`, `FALLBACK`, `RECOVERED`, or `TRIPPED`.

## 2. `final_benchmark/final_controller_summary.csv` (6 rows)
- **Population:** Aggregated per-controller metrics across all 36 runs.
- **Columns:** `method`, `total_runs`, `completed_runs`, `safe_runs`, `safe_run_rate_pct` (`%`), `trip_count`, `total_constraint_violations`, `mean_iae_completed` (excludes tripped runs), `mean_settling_ms` (excludes tripped/unsettled runs), `mean_overshoot_v`, `mean_undershoot_v`, `worst_voltage_deviation_v`, `peak_current_a`, `unsettled_completed_runs`, `total_gain_updates`.

## 3. `final_benchmark/final_paired_improvements.csv` (30 rows)
- **Population:** Scenario-seed pairs where both CASGS-RV and baseline completed without tripping.
- **Columns:** `baseline`, `metric` (`iae`, `settling_time_ms`, `overshoot_v`, `undershoot_v`, `max_deviation_v`), `total_pairs`, `both_completed_pairs`, `valid_metric_pairs`, `mean_improvement_pct`, `median_improvement_pct`, `baseline_only_trips`, `casgs_only_trips`.

## 4. `final_benchmark/final_approval_summary.csv` (12 rows)
- **Population:** 12 autonomous approval evaluations (`0.30 s` observation window).
- **Columns:** `category`, `scenario`, `seed`, `decision` (`APPROVE`/`HOLD`), `stage` (`RLS`/`INDEPENDENT_VALIDATION`/`GATE1`/`GATE2`/`GATE3`), `reason`, `approved_kp`, `approved_ki`, `rls_converged`, `independent_passed`, `fresh`, `estimated_capacitance_f`, `estimate_age_s`, `overall_certainty`, `twin_rmse_v`, `mean_improvement_pct`, `worst_improvement_pct`, `passed_replay_cases`, `total_replay_cases`, `replay_latency_ms`, `execution_time_s`. (`NaN` when blocked upstream before Gate 3.)

## 5. `ablation/ablation_summary.csv` (5 rows) & `ablation_candidates.csv` (48 rows)
- **Population:** 48 counterfactual candidate evaluations across 5 gate configurations (`Full CASGS-RV`, `Without Gate 1`, `Without Gate 2`, `Without Gate 3`, `Without All Gates`).
- **Key Columns:** `candidate_id`, `scenario`, `kp`, `ki`, `gate1_passed`, `gate2_passed`, `gate3_passed`, `overall_certainty`, `replay_passed_cases`, `replay_total_cases`, `independent_safe`, `independent_trips`, `independent_violations`.

## 6. `safe_gains.csv` (25 rows) & `unsafe_gains.csv` (156 rows)
- **Columns:** `gain_id`, `source`, `kp`, `ki`, `mean_cost`, `worst_cost`, `mean_iae`, `worst_voltage_deviation_v`, `peak_current_a`, `total_violations`, `total_trips`, `passed_scenarios`, `total_scenarios`, `globally_safe`.
