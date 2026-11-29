"""
Workflow Adapter (Tasks 19 & 21)
Maps actual backend approval, candidate audit, replay, deployment, and runtime
records into the 12 sequential CASGS-RV supervisory workflow stages.
"""
from typing import Any


def build_workflow_stages(adapted: dict, candidate_idx: int = 0) -> list[dict[str, Any]]:
    """Build 12 data-driven workflow stage dicts from normalized simulation output."""
    scen = adapted.get("scenario", {})
    app = adapted.get("approval", {})
    cands = adapted.get("candidate_audit", [])
    bm = adapted.get("baseline_metrics", {})
    am = adapted.get("adaptive_metrics", {})
    dep_log = adapted.get("deployment_log", [])
    rt_log = adapted.get("runtime_log", [])
    adaptive = adapted.get("adaptive", {})
    baseline = adapted.get("baseline", {})

    cand = cands[candidate_idx] if (cands and 0 <= candidate_idx < len(cands)) else {}
    decision = str(app.get("decision", "HOLD")).upper()
    app_stage = str(app.get("stage", "UNKNOWN")).upper()
    rls_ok = bool(app.get("rls_converged", False))
    iv_ok = bool(app.get("independent_passed", False))
    gain_updates = int(adapted.get("gain_updates", 0))
    tripped = bool(am.get("tripped", False))
    safety_state = str(adaptive.get("final_safety_state", "NORMAL")).upper()

    g1_dec = str(cand.get("gate1_decision", "NOT EVALUATED")).upper() if cand else "NOT EVALUATED"
    g2_dec = str(cand.get("gate2_decision", "NOT EVALUATED")).upper() if cand else "NOT EVALUATED"
    g3_dec = str(cand.get("gate3_decision", "NOT EVALUATED")).upper() if cand else "NOT EVALUATED"

    if not rls_ok or not iv_ok or not cand:
        g1_dec = "NOT EVALUATED" if not cand else g1_dec
        g2_dec = "NOT EVALUATED"
        g3_dec = "NOT EVALUATED"
    elif g1_dec in {"REJECT", "FAIL"}:
        g2_dec = "NOT EVALUATED"
        g3_dec = "NOT EVALUATED"
    elif g2_dec in {"HOLD", "REJECT", "FAIL", "NOT EVALUATED"}:
        g3_dec = "NOT EVALUATED"

    def _status_slug(st_str: str) -> str:
        s = st_str.upper()
        if s in {"COMPLETE", "ACTIVE", "CONVERGED", "PASS", "PASSED", "ACCEPT", "APPROVE", "DEPLOYED", "NORMAL"}:
            return "approved"
        if s in {"HOLD", "HELD", "ROLLBACK", "FALLBACK", "RECOVERED"}:
            return "hold"
        if s in {"REJECT", "FAIL", "FAILED", "TRIP", "TRIPPED"}:
            return "reject"
        return "ineligible"

    sag_pct = (1.0 - float(scen.get("grid_sag_pu", 1.0))) * 100.0
    stages = [
        {
            "step": 1,
            "id": "operating_condition",
            "title": "Operating Condition Changes",
            "icon": "⚡",
            "focus_component": "ev_load",
            "status": "ACTIVE",
            "status_slug": "approved",
            "plain_text": "The operating conditions have changed, and the existing deterministic controller must respond.",
            "metrics": {
                "Scenario": scen.get("name", "Custom"),
                "Initial Load": f"{float(scen.get('initial_load', 0))/1000:.1f} kW",
                "Final Load": f"{float(scen.get('final_load', 0))/1000:.1f} kW",
                "Grid Sag": f"{sag_pct:.1f}%",
                "Capacitance": f"{float(scen.get('capacitance', 0.002))*1000:.2f} mF",
            },
        },
        {
            "step": 2,
            "id": "deterministic_pi",
            "title": "Deterministic Controller Response",
            "icon": "🎛️",
            "focus_component": "pi_controller",
            "status": "ACTIVE",
            "status_slug": "approved",
            "plain_text": "The existing deterministic PI controller continues regulating DC-link voltage independently of the AI.",
            "metrics": {
                "Reference V_dc": f"{adapted['specs']['v_ref_v']:.0f} V",
                "Startup Kp / Ki": f"{adapted['specs']['startup_kp']:.3f} / {adapted['specs']['startup_ki']:.1f}",
                "Baseline Peak Dev": f"{bm.get('max_deviation_v', 0):.2f} V" if bm.get("max_deviation_v") is not None else "N/A",
                "Baseline Tripped": str(bm.get("tripped", False)),
            },
        },
        {
            "step": 3,
            "id": "rls_estimation",
            "title": "Event Recording & RLS Estimation",
            "icon": "📡",
            "focus_component": "dc_capacitor",
            "status": "CONVERGED" if rls_ok else "UNCONVERGED",
            "status_slug": "approved" if rls_ok else "hold",
            "plain_text": "Voltage and current measurements are used to estimate changing DC-link capacitance online.",
            "metrics": {
                "Estimated C_hat": f"{float(app['estimated_capacitance_f'])*1000:.3f} mF" if app.get("estimated_capacitance_f") is not None else "N/A",
                "RLS Converged": str(rls_ok),
                "Update Count": str(app.get("rls_updates", "N/A")),
                "Covariance": f"{app.get('rls_covariance'):.5f}" if app.get("rls_covariance") is not None else "N/A",
                "Estimate Age": f"{app.get('estimate_age_s'):.4f} s" if app.get("estimate_age_s") is not None else "N/A",
            },
        },
        {
            "step": 4,
            "id": "independent_validation",
            "title": "Independent Parameter Validation",
            "icon": "🔍",
            "focus_component": "voltage_sensor",
            "status": "PASS" if iv_ok else ("NOT EVALUATED" if not rls_ok else "FAIL"),
            "status_slug": "approved" if iv_ok else ("ineligible" if not rls_ok else "reject"),
            "plain_text": "A secondary physical residual check verifies whether the RLS capacitance estimate can be trusted.",
            "metrics": {
                "Validation Passed": str(iv_ok),
                "Normalized Residual": f"{app.get('independent_residual'):.6f}" if app.get("independent_residual") is not None else "N/A",
                "Informative Windows": str(app.get("independent_windows", "N/A")),
                "Strict RT Fresh": str(adapted.get("real_time_eligible", False)),
            },
        },
        {
            "step": 5,
            "id": "gp_recommendation",
            "title": "AI Gain Recommendation (GP)",
            "icon": "🧠",
            "focus_component": "ai_supervisor",
            "status": "COMPLETE" if cand else "NOT EVALUATED",
            "status_slug": "approved" if cand else "ineligible",
            "plain_text": "The Gaussian Process model proposes candidate PI gains but cannot deploy them directly.",
            "metrics": {
                "Candidates Shortlisted": str(len(cands)),
                "Selected Rank": f"#{cand.get('rank', 1)}" if cand else "N/A",
                "Proposed Kp / Ki": f"{cand.get('proposed_kp', 0):.3f} / {cand.get('proposed_ki', 0):.1f}" if cand else "N/A",
                "Predicted Cost": f"{cand.get('predicted_cost'):.4f}" if cand.get("predicted_cost") is not None else "N/A",
                "Uncertainty (log-std)": f"{cand.get('uncertainty_log'):.4f}" if cand.get("uncertainty_log") is not None else "N/A",
                "Out of Domain": str(cand.get("out_of_domain", False)) if cand else "N/A",
            },
        },
        {
            "step": 6,
            "id": "gate1",
            "title": "Gate 1: Empirical Safe Region",
            "icon": "🛡️",
            "focus_component": "gate1_module",
            "status": g1_dec,
            "status_slug": _status_slug(g1_dec),
            "plain_text": "Checks whether proposed gains lie inside empirically tested safe samples (not a formal continuous proof).",
            "metrics": {
                "Gate 1 Decision": g1_dec,
                "Verified Kp / Ki": f"{cand.get('verified_kp', 0):.3f} / {cand.get('verified_ki', 0):.1f}" if cand and cand.get("verified_kp") is not None else "N/A",
                "Reason": str(cand.get("gate1_reason", "Not evaluated")) if cand else "Blocked upstream",
            },
        },
        {
            "step": 7,
            "id": "gate2",
            "title": "Gate 2: Certainty Verification",
            "icon": "📊",
            "focus_component": "gate2_module",
            "status": g2_dec,
            "status_slug": _status_slug(g2_dec),
            "plain_text": "Evaluates GP, safe-region, and sensor certainty against the 70% threshold to block uncertain proposals.",
            "metrics": {
                "Gate 2 Decision": g2_dec,
                "Overall Certainty": f"{cand.get('overall_certainty')*100:.1f}%" if cand.get("overall_certainty") is not None else "N/A",
                "GP / Region / Sensor": (
                    f"{cand.get('gp_certainty', 0)*100:.0f}% / {cand.get('region_certainty', 0)*100:.0f}% / {cand.get('sensor_certainty', 0)*100:.0f}%"
                    if cand.get("gp_certainty") is not None else "N/A"
                ),
                "Reason": str(cand.get("gate2_reason", "Not evaluated")) if cand else "Blocked upstream",
            },
        },
        {
            "step": 8,
            "id": "gate3",
            "title": "Gate 3: Digital Twin Replay",
            "icon": "🔬",
            "focus_component": "digital_twin",
            "status": g3_dec,
            "status_slug": _status_slug(g3_dec),
            "plain_text": "Simulates 9 robustness cases (±15% capacitance × 3 noise seeds) on a calibrated digital twin.",
            "metrics": {
                "Gate 3 Decision": g3_dec,
                "Twin RMSE": f"{cand.get('twin_rmse_v'):.4f} V" if cand.get("twin_rmse_v") is not None else "N/A",
                "Passed Replay Cases": f"{cand.get('passed_cases', 0)} / {cand.get('total_cases', 0)}" if g3_dec != "NOT EVALUATED" else "N/A",
                "Mean / Worst Imp": (
                    f"{cand.get('mean_improvement_pct', 0):.2f}% / {cand.get('worst_improvement_pct', 0):.2f}%"
                    if cand.get("mean_improvement_pct") is not None else "N/A"
                ),
            },
        },
        {
            "step": 9,
            "id": "supervisory_decision",
            "title": "Final AI Supervisory Decision",
            "icon": "✅" if decision == "APPROVE" else "⏸️",
            "focus_component": "ai_supervisor",
            "status": decision,
            "status_slug": _status_slug(decision),
            "plain_text": adapted["explanation"]["plain_summary"],
            "metrics": {
                "Decision": decision,
                "Limiting Stage": app_stage,
                "Reason": str(app.get("reason", "N/A")),
                "Compute Time": f"{app.get('execution_time_s'):.3f} s" if app.get("execution_time_s") is not None else "N/A",
            },
        },
        {
            "step": 10,
            "id": "gain_deployment",
            "title": "Verified Gain Deployment",
            "icon": "🚀",
            "focus_component": "pi_controller",
            "status": "DEPLOYED" if (decision == "APPROVE" and gain_updates > 0) else "HELD",
            "status_slug": "approved" if (decision == "APPROVE" and gain_updates > 0) else "ineligible",
            "plain_text": (
                "Approved gains ramped smoothly in rate-limited bumpless steps."
                if (decision == "APPROVE" and gain_updates > 0)
                else "Deployment skipped because approval was held; startup gains retained."
            ),
            "metrics": {
                "Gain Updates": str(gain_updates),
                "Target Reached": str(adapted.get("target_reached", False)),
                "Deployment Events": str(len(dep_log)),
                "Final Active Kp / Ki": (
                    f"{adaptive['kp_history'][-1]:.3f} / {adaptive['ki_history'][-1]:.1f}"
                    if adaptive.get("kp_history") else "N/A"
                ),
            },
        },
        {
            "step": 11,
            "id": "runtime_monitoring",
            "title": "Runtime Safety Monitoring",
            "icon": "🚨" if tripped else "🔒",
            "focus_component": "safety_monitor",
            "status": safety_state,
            "status_slug": _status_slug(safety_state),
            "plain_text": adapted["explanation"]["protection_note"],
            "metrics": {
                "Final Safety State": safety_state,
                "Tripped": str(tripped),
                "AI Locked": str(adaptive.get("ai_locked", False)),
                "Recorded Events": str(len(rt_log)),
            },
        },
        {
            "step": 12,
            "id": "performance_evaluation",
            "title": "Final Performance Evaluation",
            "icon": "📈",
            "focus_component": "ev_load",
            "status": "TRIPPED" if tripped else "COMPLETE",
            "status_slug": "reject" if tripped else "approved",
            "plain_text": "Compares Startup PI vs CASGS-RV simulation metrics (simulation control performance, not energy efficiency).",
            "metrics": {
                "Baseline / CASGS IAE": (
                    f"{bm.get('iae', 0):.4f} / {am.get('iae', 0):.4f}"
                    if bm.get("iae") is not None and am.get("iae") is not None else "N/A"
                ),
                "IAE Improvement": f"{adapted.get('iae_improvement_pct'):.2f}%" if adapted.get("iae_improvement_pct") is not None else "N/A (Tripped/Invalid)",
                "Violations (Base / CASGS)": f"{bm.get('constraint_violations', 0)} / {am.get('constraint_violations', 0)}",
                "Max Deviation (CASGS)": f"{am.get('max_deviation_v', 0):.2f} V" if am.get("max_deviation_v") is not None else "N/A",
            },
        },
    ]
    return stages
