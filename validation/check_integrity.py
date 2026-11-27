"""
STEP 15.2 — Project Integrity, Dependency, Model & Dataset Validation
"""
import hashlib
import importlib
import json
import os
import py_compile
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
for _p in (SRC_DIR, ROOT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from casgs_rv.core.config import GP_FEATURES, GP_MODEL_PATH, REFINED_GP_MODEL_PATH, PSO_MODEL_PATH


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_source_and_assets() -> dict:
    py_files = []
    for dirpath, dirnames, filenames in os.walk(ROOT_DIR):
        dirnames[:] = [
            d for d in dirnames
            if d not in {".venv", ".venv_validation", ".git", "__pycache__", "scratch", "ui_step14b_backup"}
            and not d.startswith(".venv")
        ]
        for fname in sorted(filenames):
            if fname.endswith(".py") and not fname.endswith("_backup.py"):
                py_files.append(Path(dirpath) / fname)

    compile_errors = []
    for pf in py_files:
        try:
            py_compile.compile(str(pf), doraise=True)
        except py_compile.PyCompileError as exc:
            compile_errors.append({"file": pf.relative_to(ROOT_DIR).as_posix(), "error": str(exc)})

    core_modules = [
        "casgs_rv.core.config",
        "casgs_rv.plant.plant",
        "casgs_rv.plant.disturbances",
        "casgs_rv.control.controller",
        "casgs_rv.control.baseline_controllers",
        "casgs_rv.ai.gp_model",
        "casgs_rv.ai.candidate_selection",
        "casgs_rv.verification.safe_region",
        "casgs_rv.verification.safe_region_refinement",
        "casgs_rv.verification.gain_sampling",
        "casgs_rv.verification.gate1",
        "casgs_rv.verification.gate2",
        "casgs_rv.verification.gate3",
        "casgs_rv.estimation.rls_estimator",
        "casgs_rv.estimation.noise_robust_rls",
        "casgs_rv.estimation.independent_validation",
        "casgs_rv.estimation.sensor_health",
        "casgs_rv.estimation.event_recorder",
        "casgs_rv.deployment.gain_deployment",
        "casgs_rv.safety.runtime_monitor",
        "casgs_rv.simulation.simulation",
        "casgs_rv.simulation.protected_simulation",
        "casgs_rv.simulation.adaptive_simulation",
        "casgs_rv.evaluation.cost_function",
        "casgs_rv.evaluation.metrics",
        "casgs_rv.evaluation.performance_evaluation",
        "casgs_rv.pipeline.autonomous_approval",
        "casgs_rv.pipeline.end_to_end",
        "casgs_rv.dashboard.utils",
        "casgs_rv.dashboard.components",
        "casgs_rv.dashboard.charts",
        "casgs_rv.dashboard.navigation",
        "casgs_rv.dashboard.views",
        "experiments.benchmark_scenarios",
        "experiments.final_benchmark",
        "experiments.gate_ablation",
        "experiments.final_performance_report",
    ]
    import_errors = []
    for mod in core_modules:
        try:
            importlib.import_module(mod)
        except Exception as exc:
            import_errors.append({"module": mod, "error": str(exc)})

    required_assets = [
        ".streamlit/config.toml",
        "assets/styles.css",
        "app.py",
        "src/casgs_rv/dashboard/utils.py",
        "requirements.txt",
    ]
    missing_assets = [a for a in required_assets if not (ROOT_DIR / a).exists()]

    return {
        "compiled_files_count": len(py_files),
        "compile_errors": compile_errors,
        "imported_modules_count": len(core_modules),
        "import_errors": import_errors,
        "missing_assets": missing_assets,
        "status": "PASS" if (not compile_errors and not import_errors and not missing_assets) else "FAIL",
    }


def validate_dependencies() -> dict:
    pip_check_res = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
    )
    req_lines = [
        line.strip()
        for line in (ROOT_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    pkg_names = [line.split("==")[0].split(">=")[0].split("<=")[0].strip().lower() for line in req_lines]
    duplicates = sorted({p for p in pkg_names if pkg_names.count(p) > 1})
    unpinned = [line for line in req_lines if "==" not in line]

    return {
        "python_version": sys.version.split()[0],
        "pip_check_returncode": pip_check_res.returncode,
        "pip_check_output": pip_check_res.stdout.strip() + pip_check_res.stderr.strip(),
        "requirements_count": len(req_lines),
        "duplicate_entries": duplicates,
        "unpinned_entries": unpinned,
        "status": "PASS" if (pip_check_res.returncode == 0 and not duplicates and not unpinned) else "FAIL",
    }


def validate_models(manifest_path: Path) -> dict:
    manifest_files = {}
    if manifest_path.exists():
        manifest_files = json.loads(manifest_path.read_text(encoding="utf-8")).get("files", {})

    results = {}
    all_ok = True

    for rel_path in [GP_MODEL_PATH, REFINED_GP_MODEL_PATH]:
        fpath = ROOT_DIR / rel_path
        entry = {"exists": fpath.exists()}
        if not fpath.exists():
            entry["status"] = "FAIL"
            all_ok = False
            results[rel_path] = entry
            continue

        sha = sha256_file(fpath)
        entry["sha256"] = sha
        entry["size_bytes"] = fpath.stat().st_size
        if rel_path in manifest_files:
            entry["matches_frozen_manifest"] = (sha == manifest_files[rel_path]["sha256"])
        else:
            entry["matches_frozen_manifest"] = None

        try:
            payload = joblib.load(fpath)
            if isinstance(payload, dict):
                entry["keys"] = list(payload.keys())
                features = payload.get("features", GP_FEATURES)
                entry["feature_count"] = len(features)
                entry["features_match_config"] = (list(features) == list(GP_FEATURES))
                model = payload.get("model")
                scaler = payload.get("scaler")
            else:
                model = payload
                scaler = None
                entry["features_match_config"] = True

            sample = pd.DataFrame([{
                "kp": 1.76,
                "ki": 114.5,
                "initial_load_w": 15000.0,
                "final_load_w": 22500.0,
                "grid_sag_pu": 1.0,
                "noise_std_v": 0.2,
                "sensor_delay_s": 0.0,
                "capacitance_f": 0.002,
                "load_step_time_s": 0.05,
                "load_ramp_time_s": 0.0,
                "grid_sag_start_s": 0.0,
                "grid_sag_duration_s": 0.0,
                "duration_s": 0.10,
            }])[GP_FEATURES]

            X = scaler.transform(sample) if scaler is not None else sample.values
            mean, std = model.predict(X, return_std=True)
            entry["sample_pred_mean"] = float(mean[0])
            entry["sample_pred_std"] = float(std[0])
            entry["prediction_finite"] = bool(np.isfinite(mean[0]) and np.isfinite(std[0]))
            entry["status"] = "PASS" if entry["prediction_finite"] and entry["features_match_config"] else "FAIL"
        except Exception as exc:
            entry["error"] = str(exc)
            entry["status"] = "FAIL"
            all_ok = False

        if entry["status"] != "PASS":
            all_ok = False
        results[rel_path] = entry

    pso_path = ROOT_DIR / PSO_MODEL_PATH
    pso_entry = {"exists": pso_path.exists()}
    if pso_path.exists():
        pso_data = json.loads(pso_path.read_text(encoding="utf-8"))
        pso_entry["sha256"] = sha256_file(pso_path)
        pso_entry["keys"] = list(pso_data.keys())
        pso_entry["status"] = "PASS" if "kp" in pso_data and "ki" in pso_data else "FAIL"
    else:
        pso_entry["status"] = "FAIL"
        all_ok = False
    results[PSO_MODEL_PATH] = pso_entry

    return {"status": "PASS" if all_ok else "FAIL", "models": results}


def validate_datasets() -> dict:
    expected_datasets = {
        "results/refined/safe_gains.csv": ["kp", "ki"],
        "results/refined/unsafe_gains.csv": ["kp", "ki"],
        "results/refined/final_benchmark/final_controller_summary.csv": ["method", "total_runs", "safe_runs", "safe_run_rate_pct"],
        "results/refined/final_benchmark/final_benchmark_results.csv": ["method", "scenario", "safe", "tripped"],
        "results/refined/final_benchmark/final_paired_improvements.csv": ["baseline", "metric", "mean_improvement_pct"],
        "results/refined/final_benchmark/final_approval_summary.csv": ["scenario", "decision", "stage"],
        "results/refined/ablation/ablation_summary.csv": ["configuration", "beneficial_acceptances", "unsafe_acceptances"],
        "results/refined/ablation/ablation_candidates.csv": ["candidate_id", "gate1_passed", "gate2_passed", "gate3_passed", "independent_safe"],
        "results/refined/ablation/gate_contributions.csv": ["removed_gate", "additional_acceptances", "additional_unsafe_acceptances"],
        "results/refined/final_report/final_key_metrics.csv": ["metric", "value"],
    }

    report = {}
    all_ok = True
    for rel_path, req_cols in expected_datasets.items():
        fpath = ROOT_DIR / rel_path
        if not fpath.exists():
            report[rel_path] = {"exists": False, "status": "FAIL"}
            all_ok = False
            continue
        df = pd.read_csv(fpath)
        missing_cols = [c for c in req_cols if c not in df.columns]
        report[rel_path] = {
            "exists": True,
            "rows": int(len(df)),
            "columns": list(df.columns),
            "missing_required_columns": missing_cols,
            "null_counts": {k: int(v) for k, v in df.isna().sum().to_dict().items() if v > 0},
            "status": "PASS" if (len(df) > 0 and not missing_cols) else "FAIL",
        }
        if report[rel_path]["status"] != "PASS":
            all_ok = False

    return {"status": "PASS" if all_ok else "FAIL", "datasets": report}


def run_all(output_dir: Path | None = None) -> dict:
    out = output_dir or (ROOT_DIR / "final_validation")
    out.mkdir(parents=True, exist_ok=True)

    src_res = validate_source_and_assets()
    dep_res = validate_dependencies()
    mod_res = validate_models(out / "implementation_manifest.json")
    ds_res = validate_datasets()

    integrity_summary = {
        "source_and_assets": src_res,
        "dependencies": dep_res,
        "models_status": mod_res["status"],
        "datasets_status": ds_res["status"],
        "overall_status": "PASS" if all(
            x["status"] == "PASS" for x in [src_res, dep_res, mod_res, ds_res]
        ) else "FAIL",
    }

    (out / "integrity_report.json").write_text(json.dumps(integrity_summary, indent=2), encoding="utf-8")
    (out / "model_integrity_report.json").write_text(json.dumps(mod_res, indent=2), encoding="utf-8")
    (out / "dataset_integrity_report.json").write_text(json.dumps(ds_res, indent=2), encoding="utf-8")

    dep_md = (
        f"# Dependency Validation Report (Step 15.2)\n\n"
        f"- **Python Version:** `{dep_res['python_version']}`\n"
        f"- **`pip check` Exit Code:** `{dep_res['pip_check_returncode']}`\n"
        f"- **`pip check` Output:** `{dep_res['pip_check_output']}`\n"
        f"- **Total Pinned Dependencies in `requirements.txt`:** `{dep_res['requirements_count']}`\n"
        f"- **Duplicate Entries:** `{dep_res['duplicate_entries']}`\n"
        f"- **Unpinned Entries:** `{dep_res['unpinned_entries']}`\n"
        f"- **Validation Status:** **{dep_res['status']}**\n\n"
        f"## Corrections Applied\n"
        f"- Removed duplicate unpinned `streamlit` entry from `requirements.txt`.\n"
        f"- Pinned `plotly==7.2.0` in `requirements.txt` to match the verified environment.\n"
        f"- Generated `requirements-lock.txt` from `pip freeze` for reproducible clean-environment builds.\n"
    )
    (out / "dependency_validation.md").write_text(dep_md, encoding="utf-8")
    return integrity_summary


if __name__ == "__main__":
    summary = run_all()
    print("Integrity Validation:", summary["overall_status"])
    if summary["overall_status"] != "PASS":
        sys.exit(1)
