"""Runner for Step 15.3 Integrated Backend Regression Suite."""
import csv
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
for _p in (SRC_DIR, ROOT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from validation import (
    test_plant_controller,
    test_gp_recommendation,
    test_verification_gates,
    test_estimation_validation,
    test_gain_deployment,
    test_runtime_protection,
    test_end_to_end_pipeline,
)


def run_all(output_dir: Path | None = None) -> dict:
    out = output_dir or (ROOT_DIR / "final_validation")
    out.mkdir(parents=True, exist_ok=True)

    all_records = []
    for mod in [
        test_plant_controller,
        test_gp_recommendation,
        test_verification_gates,
        test_estimation_validation,
        test_gain_deployment,
        test_runtime_protection,
        test_end_to_end_pipeline,
    ]:
        all_records.extend(mod.run_tests())

    csv_path = out / "backend_test_results.csv"
    fieldnames = [
        "test_id", "module", "description", "expected",
        "observed", "execution_time_s", "status", "failure_reason", "evidence"
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in all_records:
            writer.writerow(asdict(r))

    total = len(all_records)
    passed = sum(1 for r in all_records if r.status == "PASS")
    failed = sum(1 for r in all_records if r.status == "FAIL")
    not_tested = sum(1 for r in all_records if r.status == "NOT TESTED")
    total_time = round(sum(r.execution_time_s for r in all_records), 4)

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "not_tested": not_tested,
        "total_execution_time_s": total_time,
        "status": "PASS" if failed == 0 else "FAIL",
    }
    (out / "backend_test_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = [
        "# Backend Regression Validation Report (Step 15.3)\n",
        f"- **Total Tests:** {total}",
        f"- **Passed:** {passed}",
        f"- **Failed:** {failed}",
        f"- **Not Tested:** {not_tested}",
        f"- **Total Execution Time:** {total_time} s",
        f"- **Overall Status:** **{summary['status']}**\n",
        "| ID | Module | Description | Observed | Time (s) | Status |",
        "|---|---|---|---|---|---|",
    ]
    for r in all_records:
        obs = r.observed.replace("|", "/")
        lines.append(f"| {r.test_id} | {r.module} | {r.description} | {obs} | {r.execution_time_s:.3f} | **{r.status}** |")
    if failed > 0:
        lines.append("\n## Failures")
        for r in all_records:
            if r.status == "FAIL":
                lines.append(f"- **{r.test_id}** ({r.description}): {r.failure_reason}")
    (out / "backend_validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = run_all()
    print(f"Backend Regression Suite: {res['passed']}/{res['total_tests']} PASSED ({res['total_execution_time_s']} s)")
    if res["failed"] > 0:
        sys.exit(1)
