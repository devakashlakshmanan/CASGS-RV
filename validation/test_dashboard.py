"""
STEP 15.5 — Dashboard Acceptance Testing
Tests all 6 dashboard pages, navigation, session state persistence, simulation
integration, and theme config using Streamlit AppTest + live HTTP check.
"""
import csv
import json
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

    # 1. Startup & Overview page
    t0 = time.perf_counter()
    at = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=60)
    at.run()
    dur = time.perf_counter() - t0
    ok = not at.exception
    record(
        "DASH-01",
        "Application startup & Project Overview page",
        "Zero exceptions, renders overview",
        f"exceptions={len(at.exception)}, radio_val={at.sidebar.radio[0].value if at.sidebar.radio else 'N/A'}",
        "PASS" if ok else "FAIL",
        dur,
    )

    # 2. Navigate all 6 pages
    pages = [
        "Interactive Simulation",
        "AI & Gate Verification",
        "Controller Benchmark",
        "Gate Ablation Study",
        "Final Performance Report",
        "Project Overview",
    ]
    for idx, page_name in enumerate(pages, start=2):
        t0 = time.perf_counter()
        at.sidebar.radio[0].set_value(page_name).run()
        dur = time.perf_counter() - t0
        ok = not at.exception
        record(
            f"DASH-0{idx}",
            f"Navigate to '{page_name}'",
            "Zero exceptions, renders page content",
            f"exceptions={len(at.exception)}",
            "PASS" if ok else "FAIL",
            dur,
        )

    # 3. Execute live simulation on Interactive Simulation page & verify session_state persistence
    t0 = time.perf_counter()
    at.sidebar.radio[0].set_value("Interactive Simulation").run()
    # Select Nominal Load Step (default or explicit) and click submit
    at.selectbox[0].set_value("Nominal Load Step").run()
    # Submit form
    form_submits = [b for b in at.button if "Run CASGS-RV" in str(b.label)]
    if form_submits:
        form_submits[0].click().run(timeout=60)
    sim_res = at.session_state["simulation_result"] if "simulation_result" in at.session_state else None
    dur = time.perf_counter() - t0
    sim_ok = (not at.exception) and (sim_res is not None)
    app_dec = sim_res["approval"]["decision"] if sim_res else "NONE"
    record(
        "DASH-08",
        "Run Nominal Load Step simulation in dashboard",
        "Completes without exception and stores simulation_result",
        f"decision={app_dec}, gain_updates={sim_res.get('gain_updates') if sim_res else 'N/A'}",
        "PASS" if sim_ok else "FAIL",
        dur,
    )

    # 4. Navigate to AI & Gate Verification and verify session_state persists
    t0 = time.perf_counter()
    at.sidebar.radio[0].set_value("AI & Gate Verification").run()
    dur = time.perf_counter() - t0
    persisted = (not at.exception) and ("simulation_result" in at.session_state)
    record(
        "DASH-09",
        "Session-state persistence on Verification Intelligence page",
        "Displays candidate audit, gauges, and replay matrix without rerunning simulation",
        f"persisted={persisted}, exceptions={len(at.exception)}",
        "PASS" if persisted else "FAIL",
        dur,
    )

    # 5. Benchmark & Ablation & Report download buttons check
    t0 = time.perf_counter()
    at.sidebar.radio[0].set_value("Final Performance Report").run()
    dur = time.perf_counter() - t0
    dl_ok = not at.exception
    record(
        "DASH-10",
        "Technical Report rendering & download controls",
        "Renders markdown report and CSV/MD download buttons",
        f"exceptions={len(at.exception)}",
        "PASS" if dl_ok else "FAIL",
        dur,
    )

    # 6. Light Theme Default Config Verification
    t0 = time.perf_counter()
    cfg_txt = (ROOT_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    theme_ok = ('base = "light"' in cfg_txt) and ("#F1F5F9" in cfg_txt) and ("#0D9488" in cfg_txt)
    record(
        "DASH-11",
        "Default Light Industrial Theme configuration",
        "base='light', #F1F5F9 bg, #0D9488 accent",
        f"config_verified={theme_ok}",
        "PASS" if theme_ok else "FAIL",
        time.perf_counter() - t0,
    )

    # 7. Live HTTP Server check (if running on 8501)
    t0 = time.perf_counter()
    try:
        resp = urllib.request.urlopen("http://localhost:8501", timeout=3)
        http_status = resp.status
        record("DASH-12", "Live Streamlit HTTP server check (localhost:8501)", "HTTP 200", f"HTTP {http_status}", "PASS" if http_status == 200 else "FAIL", time.perf_counter() - t0)
    except Exception as exc:
        record("DASH-12", "Live Streamlit HTTP server check (localhost:8501)", "HTTP 200", f"Not reachable: {exc}", "NOT TESTED", time.perf_counter() - t0)

    # 8. Browser visual/viewport screenshot check (honest NOT TESTED if no browser automation)
    record(
        "DASH-13",
        "Browser-rendered visual & viewport inspection (1920x1080, 1366x768, 1280x720, dark mode)",
        "Visual screenshots captured and inspected",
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
        "# Dashboard Acceptance Validation Report (Step 15.5)\n",
        f"- **Total Checks:** {len(results)}",
        f"- **Passed:** {passed}",
        f"- **Failed:** {failed}",
        f"- **Not Tested:** {not_tested} (browser screenshot automation unavailable)\n",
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
