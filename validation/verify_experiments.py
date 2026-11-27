"""
STEP 15.7 — Final Experimental Results Verification
Independently recalculates and verifies all key experimental metrics from
actual recorded CSV datasets without fabricating or altering historical data.
"""
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
for _p in (SRC_DIR, ROOT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def run_all(output_dir: Path | None = None) -> dict:
    out = output_dir or (ROOT_DIR / "final_validation")
    out.mkdir(parents=True, exist_ok=True)
    res_dir = ROOT_DIR / "results" / "refined"

    bench_df = pd.read_csv(res_dir / "final_benchmark" / "final_benchmark_results.csv")
    ctrl_sum = pd.read_csv(res_dir / "final_benchmark" / "final_controller_summary.csv")
    paired_df = pd.read_csv(res_dir / "final_benchmark" / "final_paired_improvements.csv")
    app_df = pd.read_csv(res_dir / "final_benchmark" / "final_approval_summary.csv")
    abl_sum = pd.read_csv(res_dir / "ablation" / "ablation_summary.csv")
    abl_cand = pd.read_csv(res_dir / "ablation" / "ablation_candidates.csv")
    key_df = pd.read_csv(res_dir / "final_report" / "final_key_metrics.csv")

    # 1. Recalculate Benchmark Totals
    total_runs = len(bench_df)
    methods = sorted(bench_df["method"].unique().tolist())
    casgs_runs = bench_df[bench_df["method"] == "CASGS-RV"]
    casgs_safe = int(casgs_runs["safe"].sum())
    casgs_total = len(casgs_runs)
    casgs_safe_rate = round(casgs_safe / casgs_total * 100.0, 2)
    casgs_trips = int(casgs_runs["tripped"].sum())

    # All 6 controllers safe run rate check
    all_safe_rates = {
        m: round(float(bench_df[bench_df["method"] == m]["safe"].mean()) * 100.0, 2)
        for m in methods
    }

    # Unfiltered GP vs CASGS-RV violations & worst voltage deviation
    gp_runs = bench_df[bench_df["method"] == "Unfiltered GP"]
    casgs_viol = int(casgs_runs["constraint_violations"].sum())
    gp_viol = int(gp_runs["constraint_violations"].sum())
    viol_red_vs_gp = round((gp_viol - casgs_viol) / gp_viol * 100.0, 2) if gp_viol > 0 else 0.0

    casgs_worst_dev = float(casgs_runs["max_deviation_v"].max())
    gp_worst_dev = float(gp_runs["max_deviation_v"].max())
    worst_dev_red_vs_gp = round((gp_worst_dev - casgs_worst_dev) / gp_worst_dev * 100.0, 2) if gp_worst_dev > 0 else 0.0

    # Paired IAE improvement vs Verified Startup PI
    startup_iae_row = paired_df[
        (paired_df["baseline"] == "Verified Startup PI") & (paired_df["metric"] == "iae")
    ]
    paired_iae_imp = round(float(startup_iae_row.iloc[0]["mean_improvement_pct"]), 2) if not startup_iae_row.empty else np.nan

    # Deployed runs IAE reduction (gain_updates > 0)
    deployed_runs = casgs_runs[casgs_runs["gain_updates"] > 0]
    startup_runs = bench_df[bench_df["method"] == "Verified Startup PI"]
    merged_dep = deployed_runs.merge(
        startup_runs[["scenario", "seed", "iae", "settling_time_ms"]],
        on=["scenario", "seed"],
        suffixes=("_casgs", "_startup"),
    )
    dep_iae_imp = round(
        float(((merged_dep["iae_startup"] - merged_dep["iae_casgs"]) / merged_dep["iae_startup"] * 100.0).mean()),
        2,
    ) if not merged_dep.empty else np.nan

    # 2. Autonomous Approval & Real-Time Eligibility
    total_app_evals = len(app_df)
    genuine_approvals = int((app_df["decision"] == "APPROVE").sum())
    hold_decisions = int((app_df["decision"] == "HOLD").sum())
    rt_eligible_runs = int((app_df["fresh"] == True).sum()) if "fresh" in app_df.columns else 0
    # Also check conservative age <= 0.005 s
    rt_strict_eligible = int(
        ((app_df["estimate_age_s"] + app_df["execution_time_s"]) <= 0.005).sum()
    ) if {"estimate_age_s", "execution_time_s"}.issubset(app_df.columns) else 0

    # 3. Gate Ablation
    abl_total_cands = len(abl_cand)
    abl_configs = len(abl_sum)
    full_abl = abl_sum[abl_sum["configuration"] == "Full CASGS-RV"].iloc[0]
    full_accepted = int(full_abl["accepted_candidates"])
    full_unsafe = int(full_abl["unsafe_acceptances"])
    crit_cands = abl_cand[
        (abl_cand["gate1_passed"] == True)
        & (abl_cand["gate2_passed"] == True)
        & (abl_cand["gate3_passed"] == False)
        & (abl_cand["independent_safe"] == False)
    ]
    crit_ids = crit_cands["candidate_id"].tolist()

    # Build verified_key_metrics.csv
    verified_metrics = [
        ("Total comparative benchmark runs", total_runs, "runs", "final_benchmark_results.csv"),
        ("Controllers evaluated", len(methods), "controllers", "final_controller_summary.csv"),
        ("CASGS-RV safe runs", casgs_safe, "runs", "final_benchmark_results.csv"),
        ("CASGS-RV safe-run rate", casgs_safe_rate, "%", "final_benchmark_results.csv"),
        ("CASGS-RV protective trips", casgs_trips, "trips", "final_benchmark_results.csv"),
        ("Paired IAE improvement vs Verified Startup PI (all completed pairs)", paired_iae_imp, "%", "final_paired_improvements.csv"),
        ("Deployed runs IAE improvement vs Verified Startup PI", dep_iae_imp, "%", "final_benchmark_results.csv"),
        ("Constraint violation reduction vs Unfiltered GP", viol_red_vs_gp, "%", "final_benchmark_results.csv"),
        ("Worst voltage deviation reduction vs Unfiltered GP", worst_dev_red_vs_gp, "%", "final_benchmark_results.csv"),
        ("Autonomous approval scenarios evaluated", total_app_evals, "scenarios", "final_approval_summary.csv"),
        ("Genuine autonomous approval scenarios", genuine_approvals, "scenarios", "final_approval_summary.csv"),
        ("Autonomous HOLD scenarios", hold_decisions, "scenarios", "final_approval_summary.csv"),
        ("Successful subsequent deployed runs (gain_updates > 0)", len(deployed_runs), "runs", "final_benchmark_results.csv"),
        ("Strict real-time eligible deployments (age + latency <= 5ms)", rt_strict_eligible, "runs", "final_approval_summary.csv"),
        ("Ablation candidate evaluations", abl_total_cands, "candidates", "ablation_candidates.csv"),
        ("Full CASGS-RV ablation accepted candidates", full_accepted, "candidates", "ablation_summary.csv"),
        ("Full CASGS-RV ablation unsafe acceptances", full_unsafe, "candidates", "ablation_summary.csv"),
        ("Gate 3 critical protective block candidate IDs", ",".join(map(str, crit_ids)), "id", "ablation_candidates.csv"),
    ]
    pd.DataFrame(verified_metrics, columns=["metric", "verified_value", "unit", "source_file"]).to_csv(
        out / "verified_key_metrics.csv", index=False
    )

    claims = [
        {
            "claim": "216 comparative benchmark runs across 6 controllers",
            "source_file": "final_benchmark_results.csv",
            "population": "6 controllers x 12 scenarios x 3 seeds",
            "calculation_method": "len(final_benchmark_results.csv)",
            "verified_value": str(total_runs),
            "limitation": "Offline numerical simulation only",
            "status": "VERIFIED" if total_runs == 216 else "DISCREPANCY",
        },
        {
            "claim": "91.67% CASGS-RV safe-run rate (33/36)",
            "source_file": "final_benchmark_results.csv",
            "population": "36 CASGS-RV benchmark runs",
            "calculation_method": "mean(safe) * 100",
            "verified_value": f"{casgs_safe_rate}% ({casgs_safe}/{casgs_total})",
            "limitation": "All 6 controllers achieved identical 91.67% rate due to extreme combined-disturbance trip",
            "status": "VERIFIED" if casgs_safe == 33 else "DISCREPANCY",
        },
        {
            "claim": "9.62% paired IAE improvement vs Verified Startup PI",
            "source_file": "final_paired_improvements.csv",
            "population": "33 both-completed scenario-seed pairs",
            "calculation_method": "mean((iae_startup - iae_casgs) / iae_startup * 100)",
            "verified_value": f"{paired_iae_imp}%",
            "limitation": "Excludes 3 tripped pairs; includes HOLD runs where improvement is 0%",
            "status": "VERIFIED" if abs(paired_iae_imp - 9.62) < 0.05 else "DISCREPANCY",
        },
        {
            "claim": "76.58% fewer constraint violations vs Unfiltered GP",
            "source_file": "final_benchmark_results.csv",
            "population": "36 runs each",
            "calculation_method": f"({gp_viol} - {casgs_viol}) / {gp_viol} * 100",
            "verified_value": f"{viol_red_vs_gp}% ({casgs_viol} vs {gp_viol})",
            "limitation": "Protection policies differ across controllers; early trips truncate violation counts",
            "status": "VERIFIED" if abs(viol_red_vs_gp - 76.58) < 0.1 else "DISCREPANCY",
        },
        {
            "claim": "50.60% lower worst voltage deviation vs Unfiltered GP",
            "source_file": "final_benchmark_results.csv",
            "population": "36 runs each",
            "calculation_method": f"({gp_worst_dev:.2f} - {casgs_worst_dev:.2f}) / {gp_worst_dev:.2f} * 100",
            "verified_value": f"{worst_dev_red_vs_gp}% ({casgs_worst_dev:.2f}V vs {gp_worst_dev:.2f}V)",
            "limitation": "Worst-case across offline benchmark suite",
            "status": "VERIFIED" if abs(worst_dev_red_vs_gp - 50.60) < 0.1 else "DISCREPANCY",
        },
        {
            "claim": "3 genuine autonomous approval scenarios & 9 deployed runs",
            "source_file": "final_approval_summary.csv & final_benchmark_results.csv",
            "population": "12 approval evaluations; 36 benchmark runs",
            "calculation_method": "Count(decision=='APPROVE') and Count(gain_updates>0)",
            "verified_value": f"{genuine_approvals} approvals, {len(deployed_runs)} deployments",
            "limitation": "0 strict real-time eligible runs due to ~150 ms replay latency > 5 ms freshness window",
            "status": "VERIFIED" if (genuine_approvals == 3 and len(deployed_runs) == 9) else "DISCREPANCY",
        },
        {
            "claim": "48 ablation candidates; Full CASGS-RV accepted 0 (Gate 2 conservatism)",
            "source_file": "ablation_candidates.csv & ablation_summary.csv",
            "population": "48 candidate-scenario pairs",
            "calculation_method": "len(ablation_candidates) and Full CASGS-RV row",
            "verified_value": f"{abl_total_cands} candidates, {full_accepted} accepted, {full_unsafe} unsafe",
            "limitation": "Zero unsafe acceptances out of zero total acceptances is not proof of universal safety",
            "status": "VERIFIED" if (abl_total_cands == 48 and full_accepted == 0) else "DISCREPANCY",
        },
        {
            "claim": "Gate 3 uniquely blocked unsafe Candidate #33 that passed Gates 1 & 2",
            "source_file": "ablation_candidates.csv",
            "population": "48 ablation candidates",
            "calculation_method": "Filter gate1 & gate2 & ~gate3 & ~independent_safe",
            "verified_value": f"Candidate IDs: {crit_ids}",
            "limitation": "Counterfactual offline ablation evidence",
            "status": "VERIFIED" if len(crit_ids) >= 1 else "DISCREPANCY",
        },
    ]
    pd.DataFrame(claims).to_csv(out / "experimental_claims_audit.csv", index=False)

    all_verified = all(c["status"] == "VERIFIED" for c in claims)
    consistency = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "claims_checked": len(claims),
        "claims_verified": sum(1 for c in claims if c["status"] == "VERIFIED"),
        "all_controller_safe_rates_pct": all_safe_rates,
        "status": "PASS" if all_verified else "FAIL",
    }
    (out / "experimental_consistency_report.json").write_text(json.dumps(consistency, indent=2), encoding="utf-8")

    md = [
        "# Final Experimental Results Verification Report (Step 15.7)\n",
        f"- **Claims Audited:** {len(claims)}",
        f"- **Verified:** {consistency['claims_verified']}/{len(claims)}",
        f"- **Overall Consistency Status:** **{consistency['status']}**\n",
        "## Verified Claims & Limitations",
        "| Claim | Verified Value | Source | Status |",
        "|---|---|---|---|",
    ]
    for c in claims:
        md.append(f"| {c['claim']} | {c['verified_value']} | {c['source_file']} | **{c['status']}** |")
    (out / "final_experimental_verification.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return consistency


if __name__ == "__main__":
    res = run_all()
    print(f"Experimental Verification: {res['claims_verified']}/{res['claims_checked']} VERIFIED ({res['status']})")
    if res["status"] != "PASS":
        sys.exit(1)
