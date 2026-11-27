"""Step 15.3 Regression Tests: Rate-Limited Bumpless Gain Deployment."""
import pandas as pd
from casgs_rv.core.config import (
    REFINED_SAFE_GAIN_PATH,
    STARTUP_KP,
    STARTUP_KI,
    V_REF,
    KP_RATE_LIMIT,
    KI_RATE_LIMIT,
    GAIN_UPDATE_INTERVAL_S,
    BUMPLESS_TOL_A,
    DT,
)
from casgs_rv.control.controller import PIController
from casgs_rv.deployment.gain_deployment import GainDeploymentManager
from casgs_rv.verification.gate3 import Gate3Result
from validation.test_utils import run_test_case


def _make_synthetic_gate3(kp, ki, decision="APPROVE", passed=True):
    return Gate3Result(
        decision=decision,
        passed=passed,
        kp=kp,
        ki=ki,
        twin_rmse_v=0.1,
        twin_max_error_v=0.5,
        worst_improvement_pct=5.0,
        mean_improvement_pct=8.0,
        passed_cases=9,
        total_cases=9,
        latency_ms=150.0,
        reason="Synthetic unit test fixture",
    )


def run_tests():
    records = []
    safe_df = pd.read_csv(REFINED_SAFE_GAIN_PATH)

    def t_reject_unapproved():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl, safe_gain_path=REFINED_SAFE_GAIN_PATH)
        hold_g3 = _make_synthetic_gate3(float(safe_df.iloc[-1]["kp"]), float(safe_df.iloc[-1]["ki"]), decision="HOLD", passed=False)
        res = mgr.request_deployment(hold_g3, t=0.10)
        assert res["decision"] == "HOLD", f"Expected HOLD for unapproved Gate3Result, got {res}"
        assert mgr.state == "IDLE", f"Manager should remain IDLE on HOLD: {mgr.state}"
        return f"decision={res['decision']}, state={mgr.state}", "GainDeploymentManager.request_deployment(HOLD)"

    def t_rate_limited_bumpless_deploy():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl, safe_gain_path=REFINED_SAFE_GAIN_PATH)
        # Pick a target gain different from startup in safe_df
        target_row = safe_df.iloc[-1]
        for _, r in safe_df.iterrows():
            if abs(float(r["kp"]) - STARTUP_KP) > 0.1:
                target_row = r
                break
        target_kp, target_ki = float(target_row["kp"]), float(target_row["ki"])
        app_g3 = _make_synthetic_gate3(target_kp, target_ki, decision="APPROVE", passed=True)
        res = mgr.request_deployment(app_g3, t=0.10)
        assert res["decision"] in {"QUEUED", "NO_CHANGE"}, f"Expected QUEUED/NO_CHANGE, got {res}"

        max_dkp = KP_RATE_LIMIT * GAIN_UPDATE_INTERVAL_S + 1e-9
        max_dki = KI_RATE_LIMIT * GAIN_UPDATE_INTERVAL_S + 1e-9
        prev_kp, prev_ki = ctrl.kp, ctrl.ki
        max_jump = 0.0
        for step in range(5000):
            t = 0.10 + step * DT
            # Keep voltage within DEPLOYMENT_MAX_ERROR_V
            mgr.update(t, measured_voltage=V_REF - 1.0, sensor_healthy=True)
            dkp = abs(ctrl.kp - prev_kp)
            dki = abs(ctrl.ki - prev_ki)
            assert dkp <= max_dkp, f"Kp rate limit exceeded: {dkp} > {max_dkp}"
            assert dki <= max_dki, f"Ki rate limit exceeded: {dki} > {max_dki}"
            prev_kp, prev_ki = ctrl.kp, ctrl.ki
            if mgr.history:
                max_jump = max(max_jump, abs(mgr.history[-1].get("output_jump_a", 0.0)))
        assert max_jump <= BUMPLESS_TOL_A + 1e-7, f"Bumpless jump exceeded tolerance: {max_jump}"
        return f"final=({ctrl.kp:.3f},{ctrl.ki:.1f}), max_jump={max_jump:.2e} A", "Rate-limited bumpless deployment (synthetic Gate3 fixture)"

    def t_cancel_deployment():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl, safe_gain_path=REFINED_SAFE_GAIN_PATH)
        target_row = safe_df.iloc[-1]
        app_g3 = _make_synthetic_gate3(float(target_row["kp"]), float(target_row["ki"]))
        mgr.request_deployment(app_g3, t=0.10)
        mgr.cancel_deployment(0.12, "Test cancellation")
        assert mgr.state != "DEPLOYING", f"Expected non-deploying state after cancel, got {mgr.state}"
        return f"state={mgr.state}", "GainDeploymentManager.cancel_deployment"

    records.append(run_test_case("DEP-01", "Gain Deployment", "Reject HOLD Gate3 deployment request", "accepted=False", t_reject_unapproved))
    records.append(run_test_case("DEP-02", "Gain Deployment", "Rate-limited bumpless deployment", "Respects rate limits & bumpless tolerance", t_rate_limited_bumpless_deploy))
    records.append(run_test_case("DEP-03", "Gain Deployment", "Deployment cancellation", "Stops DEPLOYING cleanly", t_cancel_deployment))
    return records
