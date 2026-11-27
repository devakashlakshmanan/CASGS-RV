"""Step 15.3 Regression Tests: Verification Gates (Gate 1, Gate 2, Gate 3)."""
import pandas as pd
import numpy as np
from casgs_rv.core.config import (
    REFINED_SAFE_GAIN_PATH,
    REFINED_UNSAFE_GAIN_PATH,
    STARTUP_KP,
    STARTUP_KI,
    C_NOMINAL,
    GATE2_CERTAINTY_THRESHOLD,
)
from casgs_rv.verification.gate1 import SafeGainGate
from casgs_rv.verification.gate2 import CertaintyGate
from casgs_rv.verification.gate3 import ReplayVerificationGate
from casgs_rv.estimation.sensor_health import SensorStatus
from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.simulation import simulate
from casgs_rv.estimation.event_recorder import record_event
from validation.test_utils import run_test_case


def run_tests():
    records = []
    safe_df = pd.read_csv(REFINED_SAFE_GAIN_PATH)
    unsafe_df = pd.read_csv(REFINED_UNSAFE_GAIN_PATH)
    g1 = SafeGainGate(safe_path=REFINED_SAFE_GAIN_PATH, unsafe_path=REFINED_UNSAFE_GAIN_PATH)
    g2 = CertaintyGate(threshold=GATE2_CERTAINTY_THRESHOLD)
    g3 = ReplayVerificationGate()

    def t_g1_accept_safe():
        r = g1.verify(STARTUP_KP, STARTUP_KI)
        assert r.passed and r.decision == "ACCEPT", f"Expected ACCEPT, got {r.decision}: {r.reason}"
        return f"decision={r.decision}, reason={r.reason}", "SafeGainGate.verify(STARTUP)"

    def t_g1_reject_unsafe():
        u_row = unsafe_df.iloc[0]
        r = g1.verify(float(u_row["kp"]), float(u_row["ki"]))
        assert not r.passed and r.decision == "REJECT", f"Expected REJECT, got {r.decision}"
        return f"decision={r.decision}, reason={r.reason}", "SafeGainGate.verify(unsafe sample)"

    def t_g1_invalid_gains():
        r = g1.verify(-1.0, 0.0)
        assert not r.passed and r.decision == "REJECT", f"Expected REJECT for negative Kp, got {r.decision}"
        return f"decision={r.decision}, reason={r.reason}", "SafeGainGate.verify(-1.0, 0.0)"

    def t_g2_high_certainty():
        # Pick the safe gain farthest from any unsafe gain
        best_r1 = None
        best_dist = -1.0
        for _, row in safe_df.iterrows():
            cand_r1 = g1.verify(float(row["kp"]), float(row["ki"]))
            if cand_r1.passed and cand_r1.unsafe_distance > best_dist:
                best_dist = cand_r1.unsafe_distance
                best_r1 = cand_r1
        ss = SensorStatus(measured_voltage=800.0, noise_std=0.1, delay_s=0.0, sample_age_s=0.001, residual_v=0.2, data_available=True)
        r2 = g2.verify(best_r1, uncertainty_log=0.02, sensor_status=ss, out_of_domain=False)
        assert r2.passed and r2.decision == "PASS", f"Expected PASS, got {r2.decision} ({r2.overall_certainty:.3f}): {r2.reason}"
        return f"decision={r2.decision}, certainty={r2.overall_certainty:.3f}", "CertaintyGate.verify"

    def t_g2_high_uncertainty_hold():
        r1 = g1.verify(STARTUP_KP, STARTUP_KI)
        ss = SensorStatus(measured_voltage=800.0, noise_std=0.1, delay_s=0.0, sample_age_s=0.001, residual_v=0.2, data_available=True)
        r2 = g2.verify(r1, uncertainty_log=5.0, sensor_status=ss, out_of_domain=False)
        assert not r2.passed and r2.decision == "HOLD", f"Expected HOLD for high uncertainty, got {r2.decision}"
        return f"decision={r2.decision}, reason={r2.reason}", "CertaintyGate high-uncertainty HOLD"

    def t_g3_replay_gate():
        # Run a short nominal event and test Gate 3 with a safe gain
        scen = DisturbanceScenario(name="Nominal Load Step", initial_load=15000.0, final_load=22500.0, load_step_time=0.05, duration=0.15, seed=42)
        sim_res = simulate(kp=STARTUP_KP, ki=STARTUP_KI, scenario=scen)
        event = record_event(sim_res)
        # Pick a safe gain with high unsafe_distance
        best_r1 = max((g1.verify(float(r["kp"]), float(r["ki"])) for _, r in safe_df.iterrows()), key=lambda x: x.unsafe_distance)
        ss = SensorStatus(measured_voltage=800.0, noise_std=0.1, delay_s=0.0, sample_age_s=0.001, residual_v=0.2, data_available=True)
        r2 = g2.verify(best_r1, uncertainty_log=0.02, sensor_status=ss, out_of_domain=False)
        r3 = g3.verify(event, r2, estimated_capacitance=C_NOMINAL, rls_converged=True, estimate_age_s=0.001)
        assert r3.decision in {"APPROVE", "HOLD"}, f"Unexpected Gate 3 decision: {r3.decision}"
        assert r3.total_cases > 0, "Expected replay cases > 0"
        return f"decision={r3.decision}, passed_cases={r3.passed_cases}/{r3.total_cases}, rmse={r3.twin_rmse_v:.4f}V", "ReplayVerificationGate.verify"

    records.append(run_test_case("G1-01", "Gate 1", "Accept empirically verified gain", "ACCEPT", t_g1_accept_safe))
    records.append(run_test_case("G1-02", "Gate 1", "Reject known unsafe gain sample", "REJECT", t_g1_reject_unsafe))
    records.append(run_test_case("G1-03", "Gate 1", "Reject invalid negative gain", "REJECT", t_g1_invalid_gains))
    records.append(run_test_case("G2-01", "Gate 2", "Pass high-certainty safe candidate", "PASS (>= 0.70)", t_g2_high_certainty))
    records.append(run_test_case("G2-02", "Gate 2", "Hold on excessive GP uncertainty", "HOLD", t_g2_high_uncertainty_hold))
    records.append(run_test_case("G3-01", "Gate 3", "Robust twin replay evaluation", "APPROVE or HOLD with 9 replay cases", t_g3_replay_gate))
    return records
