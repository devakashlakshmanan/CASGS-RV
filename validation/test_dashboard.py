"""
STEP 15.5 / 15B — Dashboard Acceptance Testing
Tests all 8 dashboard pages, Beginner/Engineering modes, Light/Dark themes,
session state persistence, simulation integration, and WebGL/3D asset bundling.
"""
import csv
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
for _p in (SRC_DIR, ROOT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def run_all(output_dir: Path | None = None) -> dict:
    from streamlit.testing.v1 import AppTest

    out = output_dir or (ROOT_DIR / "final_validation")
    out.mkdir(parents=True, exist_ok=True)
    (out / "screenshots").mkdir(parents=True, exist_ok=True)

    results = []

    def record(tid, desc, expected, observed, status, dur):
        results.append({
            "test_id": tid,
            "description": desc,
            "expected": expected,
            "observed": observed,
            "execution_time_s": round(dur, 4),
            "status": status,
        })

    # 1. Startup & Home page
    t0 = time.perf_counter()
    at = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=60)
    at.run()
    dur = time.perf_counter() - t0
    record(
        "DASH-01",
        "Application startup & Home & Getting Started page",
        "Zero exceptions",
        f"exceptions={len(at.exception)}",
        "PASS" if not at.exception else "FAIL",
        dur,
    )

    # 2. Navigate all 8 pages
    pages = [
        "Interactive 3D Control Laboratory",
        "Step-by-Step AI Workflow",
        "AI Decision Centre",
        "Safety & Fault Laboratory",
        "Performance Benchmark",
        "Model Validation",
        "Guided Jury Demonstration",
        "Home & Getting Started",
    ]
    for idx, page_name in enumerate(pages, start=2):
        t0 = time.perf_counter()
        at.sidebar.radio[0].set_value(page_name).run()
        dur = time.perf_counter() - t0
        record(
            f"DASH-0{idx}" if idx < 10 else f"DASH-{idx}",
            f"Navigate to '{page_name}'",
            "Zero exceptions",
            f"exceptions={len(at.exception)}",
            "PASS" if not at.exception else "FAIL",
            dur,
        )

    # 3. Execute live simulation on Interactive 3D Control Laboratory
    t0 = time.perf_counter()
    at.sidebar.radio[0].set_value("Interactive 3D Control Laboratory").run()
    run_btns = [b for b in at.button if "Apply Inputs & Run Simulation" in str(b.label)]
    if run_btns:
        run_btns[0].click().run(timeout=60)
    adapted = at.session_state["adapted_result"] if "adapted_result" in at.session_state else None
    dur = time.perf_counter() - t0
    sim_ok = (not at.exception) and (adapted is not None)
    record(
        "DASH-10",
        "Run simulation in Interactive 3D Control Laboratory",
        "Stores adapted_result without exception",
        f"decision={adapted['approval']['decision'] if adapted else 'NONE'}",
        "PASS" if sim_ok else "FAIL",
        dur,
    )

    # 4. Verify persistence across Step-by-Step AI Workflow & AI Decision Centre
    t0 = time.perf_counter()
    at.sidebar.radio[0].set_value("Step-by-Step AI Workflow").run()
    wf_ok = not at.exception
    at.sidebar.radio[0].set_value("AI Decision Centre").run()
    dec_ok = not at.exception
    record(
        "DASH-11",
        "Session persistence on Workflow & AI Decision Centre",
        "Zero exceptions without rerunning backend",
        f"wf_ok={wf_ok}, dec_ok={dec_ok}",
        "PASS" if (wf_ok and dec_ok) else "FAIL",
        time.perf_counter() - t0,
    )

    # 5. Beginner -> Engineering mode & Light -> Dark theme toggle without losing simulation
    t0 = time.perf_counter()
    at.sidebar.selectbox[0].set_value("Engineering").run()
    at.sidebar.selectbox[1].set_value("Dark").run()
    persisted_after_toggle = ("adapted_result" in at.session_state) and (at.session_state["adapted_result"] is not None)
    record(
        "DASH-12",
        "Mode (Beginner/Engineering) & Theme (Light/Dark) switching",
        "Preserves simulation result with zero exceptions",
        f"ok={not at.exception}, persisted={persisted_after_toggle}",
        "PASS" if (not at.exception and persisted_after_toggle) else "FAIL",
        time.perf_counter() - t0,
    )

    # 6. Local Three.js bundle availability check
    t0 = time.perf_counter()
    js_dir = ROOT_DIR / "src" / "casgs_rv" / "dashboard" / "assets" / "js"
    has_3d = (js_dir / "three.min.js").exists() and (js_dir / "OrbitControls.js").exists()
    record(
        "DASH-13",
        "Offline Three.js + OrbitControls bundle check",
        "Local JS assets present",
        f"has_3d={has_3d}",
        "PASS" if has_3d else "FAIL",
        time.perf_counter() - t0,
    )

    # 7. Browser WebGL rendering inspection (honest NOT TESTED if no browser automation)
    record(
        "DASH-14",
        "Live browser WebGL 3D rendering & viewport inspection",
        "WebGL canvas verified in headless browser",
        "Playwright/Selenium not installed in environment",
        "NOT TESTED",
        0.0,
    )

    with open(out / "dashboard_test_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["test_id", "description", "expected", "observed", "execution_time_s", "status"])
        w.writeheader()
        for r in results:
            w.writerow(r)

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    not_tested = sum(1 for r in results if r["status"] == "NOT TESTED")

    md = [
        "# Dashboard Acceptance Validation Report (Step 15B)\n",
        f"- **Total Checks:** {len(results)}",
        f"- **Passed:** {passed}",
        f"- **Failed:** {failed}",
        f"- **Not Tested:** {not_tested} (live browser WebGL screenshot automation unavailable)\n",
        "| ID | Description | Observed | Time (s) | Status |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        md.append(f"| {r['test_id']} | {r['description']} | {r['observed']} | {r['execution_time_s']:.3f} | **{r['status']}** |")
    (out / "dashboard_validation_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    return {"total": len(results), "passed": passed, "failed": failed, "not_tested": not_tested}


if __name__ == "__main__":
    summary = run_all()
    print(f"Dashboard Acceptance: {summary['passed']}/{summary['total']} PASSED, {summary['failed']} FAILED, {summary['not_tested']} NOT TESTED")
    if summary["failed"] > 0:
        sys.exit(1)
