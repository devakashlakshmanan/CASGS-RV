"""Step 15.3 Regression Tests: Runtime Safety Monitoring & Protection."""
import numpy as np
from casgs_rv.core.config import STARTUP_KP, STARTUP_KI, V_REF, V_TRIP_MAX, DT
from casgs_rv.control.controller import PIController
from casgs_rv.deployment.gain_deployment import GainDeploymentManager
from casgs_rv.safety.runtime_monitor import RuntimeSafetyMonitor
from validation.test_utils import run_test_case


def run_tests():
    records = []

    def t_normal_operation():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl)
        mon = RuntimeSafetyMonitor(mgr, dt=DT)
        for step in range(200):
            mon.update(step * DT, voltage=V_REF, current=20.0, measured_voltage=V_REF, sensor_healthy=True)
        assert not mon.tripped and mon.state == "NORMAL", f"Unexpected state: {mon.state}, tripped={mon.tripped}"
        return f"state={mon.state}, tripped={mon.tripped}", "RuntimeSafetyMonitor normal operation"

    def t_hard_voltage_trip():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl)
        mon = RuntimeSafetyMonitor(mgr, dt=DT)
        mon.update(0.01, voltage=V_TRIP_MAX + 5.0, current=10.0, measured_voltage=V_TRIP_MAX + 5.0, sensor_healthy=True)
        assert mon.tripped and mon.state == "TRIPPED", f"Expected TRIPPED, got {mon.state}"
        assert mon.ai_locked, "Expected ai_locked=True after trip"
        return f"state={mon.state}, tripped={mon.tripped}, ai_locked={mon.ai_locked}", "Hard overvoltage trip"

    def t_nan_measurement():
        ctrl = PIController(kp=STARTUP_KP, ki=STARTUP_KI, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl)
        mon = RuntimeSafetyMonitor(mgr, dt=DT)
        mon.update(0.01, voltage=V_REF, current=10.0, measured_voltage=np.nan, sensor_healthy=False)
        assert mon.ai_locked or mon.state != "NORMAL" or mon.tripped, "NaN measurement did not trigger protection"
        return f"state={mon.state}, tripped={mon.tripped}, ai_locked={mon.ai_locked}", "NaN sensor measurement handling"

    def t_oscillation_rollback():
        ctrl = PIController(kp=2.5, ki=500.0, v_ref=V_REF, dt=DT)
        mgr = GainDeploymentManager(ctrl)
        mon = RuntimeSafetyMonitor(mgr, dt=DT)
        # Simulate gain change then oscillatory voltage (+/- 15V > 20V pp, >= 4 crossings in 50ms)
        mon.observe_gain_change(0.05)
        for step in range(500, 1200):
            t = step * DT
            v_osc = V_REF + 15.0 * np.sin(2 * np.pi * 100.0 * t)
            mon.update(t, voltage=v_osc, current=20.0, measured_voltage=v_osc, sensor_healthy=True)
            if mon.state in {"ROLLBACK", "FALLBACK", "TRIPPED"}:
                break
        assert mon.state in {"ROLLBACK", "FALLBACK", "TRIPPED"}, f"Expected recovery/trip on oscillation, got {mon.state}"
        return f"state={mon.state}, ai_locked={mon.ai_locked}", "Oscillation detection & recovery"

    records.append(run_test_case("MON-01", "Runtime Protection", "Normal steady-state operation", "state=NORMAL, tripped=False", t_normal_operation))
    records.append(run_test_case("MON-02", "Runtime Protection", "Hard overvoltage trip", "state=TRIPPED, ai_locked=True", t_hard_voltage_trip))
    records.append(run_test_case("MON-03", "Runtime Protection", "NaN sensor measurement handling", "Protection/AI lock triggered", t_nan_measurement))
    records.append(run_test_case("MON-04", "Runtime Protection", "Oscillation detection & rollback", "Triggers ROLLBACK/FALLBACK/TRIPPED", t_oscillation_rollback))
    return records
