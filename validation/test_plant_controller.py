"""Step 15.3 Regression Tests: Plant & PI Controller."""
import numpy as np
from casgs_rv.core.config import V_REF, I_MAX, DT, V_TRIP_MIN, V_TRIP_MAX, STARTUP_KP, STARTUP_KI
from casgs_rv.plant.plant import EVChargerPlant
from casgs_rv.control.controller import PIController
from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.simulation import simulate
from validation.test_utils import run_test_case


def run_tests():
    records = []

    def t_equilibrium():
        plant = EVChargerPlant()
        dv, di = plant.dynamics(0.0, [V_REF, 30000.0 / V_REF], 30000.0 / V_REF, 30000.0)
        assert abs(dv) < 1e-9 and abs(di) < 1e-9, f"Non-zero equilibrium derivative: dv={dv}, di={di}"
        return f"dv={dv:.2e}, di={di:.2e}", "EVChargerPlant.dynamics at 800V, 30kW"

    def t_saturation_antiwindup():
        ctrl = PIController(kp=2.0, ki=500.0, v_ref=V_REF, i_max=I_MAX, dt=DT)
        for _ in range(1000):
            u = ctrl.update(600.0)  # huge undervoltage error
        assert abs(u) <= I_MAX + 1e-9, f"Exceeded I_MAX: {u}"
        # Now step voltage back above V_REF; anti-windup should allow quick recovery
        u_after = ctrl.update(805.0)
        assert u_after < I_MAX, f"Anti-windup failed, output stayed saturated at {u_after}"
        return f"u_sat={u:.2f} A, u_recover={u_after:.2f} A", "PIController saturation & anti-windup"

    def t_bumpless_transfer():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, i_max=I_MAX, dt=DT)
        v_meas = 795.0
        ctrl.update(v_meas)
        info = ctrl.set_gains_bumpless(2.0, 200.0, v_meas)
        jump = info["output_jump_a"]
        assert jump < 1e-8, f"Bumpless transfer jump too large: {jump}"
        return f"jump={jump:.2e} A", "PIController.set_gains_bumpless"

    def t_nominal_simulation():
        scen = DisturbanceScenario(
            name="Test Nominal Step",
            initial_load=15000.0,
            final_load=22500.0,
            load_step_time=0.05,
            duration=0.15,
            seed=42,
        )
        res = simulate(kp=STARTUP_KP, ki=STARTUP_KI, scenario=scen)
        v = np.asarray(res["voltage"])
        i = np.asarray(res["current"])
        assert np.all(np.isfinite(v)) and np.all(np.isfinite(i)), "Non-finite trajectory"
        assert not res["tripped"], "Unexpected trip on nominal step"
        assert abs(v[-1] - V_REF) < 5.0, f"Final voltage {v[-1]:.2f} V did not track 800 V"
        return f"final_V={v[-1]:.2f} V, tripped={res['tripped']}", "simulation.simulate"

    def t_hard_trip_termination():
        # Unstable/bad gains under severe step should trip and terminate early
        scen = DisturbanceScenario(
            name="Test Severe Step",
            initial_load=5000.0,
            final_load=30000.0,
            load_step_time=0.02,
            grid_sag_pu=0.6,
            grid_sag_start=0.02,
            grid_sag_duration=0.08,
            duration=0.20,
            seed=42,
        )
        res = simulate(kp=0.1, ki=25.0, scenario=scen)
        assert res["tripped"], "Expected protective trip on severe sag + low gain"
        assert res["time"][-1] < scen.duration, "Simulation did not terminate early upon trip"
        return f"tripped={res['tripped']}, t_stop={res['time'][-1]:.4f} s < {scen.duration} s", "Hard trip termination"

    records.append(run_test_case("PLT-01", "Plant/PI", "Nominal plant equilibrium", "dv=0, di=0 at 800V/30kW", t_equilibrium))
    records.append(run_test_case("PLT-02", "Plant/PI", "Current saturation and anti-windup", "Output <= 45A and recovers without windup", t_saturation_antiwindup))
    records.append(run_test_case("PLT-03", "Plant/PI", "Bumpless gain transfer", "Control jump < 1e-6 A", t_bumpless_transfer))
    records.append(run_test_case("PLT-04", "Plant/PI", "Nominal closed-loop simulation", "Finite trajectory, tracks 800V, no trip", t_nominal_simulation))
    records.append(run_test_case("PLT-05", "Plant/PI", "Hard trip early termination", "Tripped=True and t_stop < duration", t_hard_trip_termination))
    return records
