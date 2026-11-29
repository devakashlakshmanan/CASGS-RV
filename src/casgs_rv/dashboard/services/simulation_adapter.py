"""
Backend-to-Frontend Data Adapter (Task 42)
Normalizes actual CASGS-RV backend simulation, approval, replay, deployment,
and runtime protection outputs into JSON-safe serializable dictionaries.
"""
from dataclasses import asdict, is_dataclass
import math
from typing import Any
import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    C_NOMINAL,
    I_MAX,
    P_RATED,
    REFINED_GP_MODEL_PATH,
    STARTUP_KI,
    STARTUP_KP,
    V_MAX,
    V_MIN,
    V_REF,
    V_TRIP_MAX,
    V_TRIP_MIN,
)


def to_json_safe(value: Any) -> Any:
    """Recursively convert NumPy/Pandas objects to JSON-safe Python types."""
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, np.ndarray):
        return [to_json_safe(v) for v in value.tolist()]
    if isinstance(value, pd.DataFrame):
        if value.empty:
            return []
        clean = value.replace([np.inf, -np.inf], np.nan)
        records = clean.to_dict(orient="records")
        return [{str(k): to_json_safe(v) for k, v in row.items()} for row in records]
    if isinstance(value, pd.Series):
        return {str(k): to_json_safe(v) for k, v in value.to_dict().items()}
    if is_dataclass(value):
        return to_json_safe(asdict(value))
    if isinstance(value, dict):
        return {str(k): to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json_safe(v) for v in value]
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _extract_trajectory(sim_res: dict) -> dict:
    keys = [
        "time",
        "voltage",
        "measured_voltage",
        "current",
        "load",
        "grid",
        "kp_history",
        "ki_history",
    ]
    out = {}
    for k in keys:
        if k in sim_res:
            out[k] = to_json_safe(sim_res[k])
    out["tripped"] = bool(sim_res.get("tripped", False))
    out["ai_locked"] = bool(sim_res.get("ai_locked", False))
    out["final_safety_state"] = str(sim_res.get("final_safety_state", "UNKNOWN"))
    t_arr = out.get("time") or []
    out["duration_actual_s"] = float(t_arr[-1]) if t_arr else 0.0
    return out


def explain_decision_plain_language(approval: dict, adaptive_metrics: dict, gain_updates: int) -> dict:
    """
    Deterministic plain-language explanation from actual backend decision codes.
    Never fabricates guarantees or hides trips.
    """
    decision = str(approval.get("decision", "HOLD")).upper()
    stage = str(approval.get("stage", "UNKNOWN")).upper()
    reason = str(approval.get("reason", "No reason recorded."))
    tripped = bool(adaptive_metrics.get("tripped", False))
    reason_low = reason.lower()

    if decision == "APPROVE":
        summary = (
            "The proposed controller gains satisfied all three verification gates "
            "(Safe Region, Certainty >= 70%, and 9-case Digital Twin Replay) and "
            "are eligible for the recorded offline rate-limited deployment."
        )
        badge_status = "approved"
    elif "domain" in reason_low or stage == "DOMAIN":
        summary = (
            "The selected operating conditions extend beyond the AI model's supported "
            "training domain. The system will not deploy an unsupported recommendation "
            "and retains the verified startup gains."
        )
        badge_status = "hold"
    elif "certainty" in reason_low or stage == "GATE2":
        summary = (
            "The AI does not have sufficient confidence in its recommendation for these "
            "operating conditions (Gate 2 certainty threshold not met). The existing "
            "verified controller gains are retained."
        )
        badge_status = "hold"
    elif stage in {"RLS", "INDEPENDENT_VALIDATION"}:
        summary = (
            f"Online capacitance estimation or independent validation did not pass ({reason}). "
            "Because the digital twin cannot be reliably calibrated, AI optimization is held "
            "and existing startup gains remain active."
        )
        badge_status = "hold"
    elif stage == "GATE3" or "replay" in reason_low or "twin" in reason_low:
        summary = (
            f"Digital Twin Replay Verification (Gate 3) withheld approval ({reason}). "
            "The existing controller gains are retained."
        )
        badge_status = "hold"
    else:
        summary = (
            f"Supervisory verification did not approve new gains at {stage} ({reason}). "
            "The deterministic startup controller remains active."
        )
        badge_status = "hold"

    if tripped:
        protection_note = (
            "During the subsequent test simulation, DC-link voltage breached the hard protection "
            f"boundary ({V_TRIP_MIN:g}–{V_TRIP_MAX:g} V), triggering an immediate protective trip."
        )
    elif gain_updates > 0 and decision == "APPROVE":
        protection_note = (
            f"Gain deployment executed {gain_updates} rate-limited bumpless steps without triggering "
            "a protective trip."
        )
    else:
        protection_note = (
            "No new AI gains were deployed; the deterministic startup PI controller regulated the DC-link."
        )

    return {
        "decision": decision,
        "stage": stage,
        "reason": reason,
        "badge_status": badge_status,
        "plain_summary": summary,
        "protection_note": protection_note,
    }


def serialize_simulation_result(raw_data: dict, experiment_id: str) -> dict:
    """Normalize `run_dashboard_simulation` output into a serializable bundle."""
    scenario = to_json_safe(raw_data["scenario"])
    approval = to_json_safe(raw_data["approval"])
    baseline_traj = _extract_trajectory(raw_data["baseline"])
    adaptive_traj = _extract_trajectory(raw_data["adaptive"])
    bm = to_json_safe(raw_data["baseline_metrics"])
    am = to_json_safe(raw_data["adaptive_metrics"])
    candidate_audit = to_json_safe(raw_data.get("candidate_audit", pd.DataFrame()))
    replay_cases = to_json_safe(raw_data.get("replay_cases", pd.DataFrame()))
    deployment_log = to_json_safe(raw_data.get("deployment_log", pd.DataFrame()))
    runtime_log = to_json_safe(raw_data.get("runtime_log", pd.DataFrame()))

    gain_updates = int(raw_data.get("gain_updates", 0))
    iae_imp = to_json_safe(raw_data.get("iae_improvement_pct"))
    rt_eligible = bool(raw_data.get("real_time_eligible", False))
    cons_age = to_json_safe(raw_data.get("conservative_age_s"))

    explanation = explain_decision_plain_language(approval, am, gain_updates)

    return {
        "experiment_id": experiment_id,
        "scenario": scenario,
        "approval": approval,
        "explanation": explanation,
        "baseline": baseline_traj,
        "adaptive": adaptive_traj,
        "baseline_metrics": bm,
        "adaptive_metrics": am,
        "candidate_audit": candidate_audit,
        "replay_cases": replay_cases,
        "deployment_log": deployment_log,
        "runtime_log": runtime_log,
        "gain_updates": gain_updates,
        "target_reached": bool(raw_data.get("target_reached", False)),
        "iae_improvement_pct": iae_imp,
        "real_time_eligible": rt_eligible,
        "conservative_age_s": cons_age,
        "timestamps": {
            "approval_observation_s": 0.30,
            "deployment_start_s": 0.10,
            "simulation_planned_s": float(scenario.get("duration", 0.80)) if isinstance(scenario, dict) else 0.80,
            "simulation_actual_s": adaptive_traj["duration_actual_s"],
            "approval_computation_s": to_json_safe(approval.get("execution_time_s")),
            "replay_computation_ms": to_json_safe(approval.get("replay_latency_ms")),
        },
        "specs": {
            "p_rated_w": P_RATED,
            "v_ref_v": V_REF,
            "c_nominal_f": C_NOMINAL,
            "i_max_a": I_MAX,
            "v_min_v": V_MIN,
            "v_max_v": V_MAX,
            "v_trip_min_v": V_TRIP_MIN,
            "v_trip_max_v": V_TRIP_MAX,
            "startup_kp": STARTUP_KP,
            "startup_ki": STARTUP_KI,
        },
    }


def check_scenario_domain(scenario_dict: dict, gp_bounds: dict | None = None) -> dict:
    """
    Classify pending scenario inputs against physical bounds and GP training domain.
    Never silently clamps unsupported inputs.
    """
    init_load = float(scenario_dict.get("initial_load", 15000.0))
    final_load = float(scenario_dict.get("final_load", 22500.0))
    sag_pu = float(scenario_dict.get("grid_sag_pu", 1.0))
    cap_f = float(scenario_dict.get("capacitance", C_NOMINAL))
    noise_v = float(scenario_dict.get("noise_std", 0.2))
    delay_s = float(scenario_dict.get("sensor_delay", 0.0))

    phys_warnings = []
    if init_load < 0 or final_load < 0:
        phys_warnings.append("Load power must be non-negative.")
    if max(init_load, final_load) > P_RATED:
        phys_warnings.append(f"Load exceeds nominal {P_RATED/1000:.0f} kW charger rating (stress / out-of-domain).")
    if sag_pu < 0.75:
        phys_warnings.append("Severe grid sag (< 0.75 p.u.) may cause converter current saturation or protective trip.")
    if abs(cap_f - C_NOMINAL) / C_NOMINAL > 0.30:
        phys_warnings.append("Capacitance deviates > ±30% from nominal 2.0 mF.")

    out_of_domain_fields = []
    if gp_bounds:
        fmin = gp_bounds.get("feature_min", {})
        fmax = gp_bounds.get("feature_max", {})
        checks = {
            "initial_load_w": init_load,
            "final_load_w": final_load,
            "grid_sag_pu": sag_pu,
            "capacitance_f": cap_f,
            "noise_std_v": noise_v,
            "sensor_delay_s": delay_s,
        }
        for feat, val in checks.items():
            if feat in fmin and feat in fmax:
                if val < float(fmin[feat]) or val > float(fmax[feat]):
                    out_of_domain_fields.append(feat)

    is_stress = (max(init_load, final_load) >= 28000.0 and sag_pu <= 0.85) or sag_pu <= 0.75
    return {
        "physically_valid": init_load >= 0 and final_load >= 0 and cap_f > 0 and sag_pu > 0,
        "in_gp_domain": len(out_of_domain_fields) == 0,
        "out_of_domain_fields": out_of_domain_fields,
        "is_stress_condition": is_stress,
        "warnings": phys_warnings,
    }
