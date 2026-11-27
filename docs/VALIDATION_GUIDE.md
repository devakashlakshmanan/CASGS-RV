# CASGS-RV Validation Guide

## 1. Test Suites & Entry Points
All Step 15 validation suites are orchestrated by [`run_final_validation.py`](../run_final_validation.py) (or [`run_validation.bat`](../run_validation.bat)):
- `--quick`: Runs project integrity, dependency check, model/dataset checks, backend regression (29 tests), safety/negative-case suite (13 tests), and experimental consistency audit (~20–30 s).
- `--full`: Runs all `--quick` checks plus dashboard acceptance tests (`AppTest`) and updates all acceptance reports.
- `--report-only`: Regenerates `FINAL_POC_ACCEPTANCE_REPORT.md` from existing artifacts in `final_validation/` without re-running simulations.

## 2. Executing Validation
```cmd
run_validation.bat --quick
run_validation.bat --full
python run_final_validation.py --report-only
```

## 3. Expected Output Artifacts (`final_validation/`)
- `integrity_report.json`, `dependency_validation.md`, `model_integrity_report.json`, `dataset_integrity_report.json`
- `backend_test_results.csv`, `backend_test_summary.json`, `backend_validation_report.md`
- `negative_case_results.csv`, `safety_invariant_results.csv`, `safety_validation_summary.json`, `safety_validation_report.md`
- `dashboard_test_results.csv`, `dashboard_validation_report.md`
- `verified_key_metrics.csv`, `experimental_claims_audit.csv`, `experimental_consistency_report.json`
- `FINAL_POC_ACCEPTANCE_REPORT.md`, `final_acceptance_checklist.csv`, `final_test_summary.json`

All validation outputs are written strictly to `final_validation/` and **never** overwrite historical datasets in `results/refined/`.

## 4. Test Pass vs. Plant Safety
A **PASS** on a negative-case test (e.g., `NEG-13` or `Combined Disturbances`) means the protection layer behaved **as designed** (e.g., triggered `TRIPPED` and locked AI when voltage breached `720–880 V`). It does **not** imply that the underlying extreme plant disturbance achieved uninterrupted operation.
