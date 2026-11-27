
from pathlib import Path
from dataclasses import replace

import pandas as pd
import numpy as np

from casgs_rv.core.config import (
    STARTUP_KP,
    STARTUP_KI,
    REFINED_SAFE_GAIN_PATH,
    REFINED_CONNECTED_GAIN_PATH,
    GAIN_MATCH_TOL
)

from casgs_rv.plant.disturbances import get_scenarios
from casgs_rv.control.controller import PIController
from casgs_rv.deployment.gain_deployment import GainDeploymentManager
from casgs_rv.safety.runtime_monitor import RuntimeSafetyMonitor
from casgs_rv.simulation.protected_simulation import simulate_protected
from casgs_rv.evaluation.metrics import evaluate


OUTPUT_DIR = Path("results/refined/runtime")

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def test_rollback_tracking():

    connected = pd.read_csv(
        REFINED_CONNECTED_GAIN_PATH
    )

    targets = connected.loc[
        connected["transition_steps"] > 0
    ]

    if len(targets) < 2:

        raise RuntimeError(
            "Two alternative gains required."
        )

    gain_a = (STARTUP_KP, STARTUP_KI)

    gain_b = tuple(
        targets.iloc[0][["kp", "ki"]]
    )

    gain_c = tuple(
        targets.iloc[1][["kp", "ki"]]
    )

    controller = PIController(
        kp=gain_a[0],
        ki=gain_a[1]
    )

    manager = GainDeploymentManager(
        controller=controller,
        safe_gain_path=REFINED_SAFE_GAIN_PATH
    )

    monitor = RuntimeSafetyMonitor(
        manager=manager
    )

    # Synthetic state-machine fixture:
    # B has already completed deployment
    # and healthy-operation confirmation.

    controller.kp, controller.ki = gain_b

    monitor.last_accepted_gains = gain_b
    monitor.observed_gains = gain_b
    monitor.rollback_gains = gain_a

    # A new unconfirmed deployment starts.

    controller.kp, controller.ki = gain_c

    monitor.observe_gain_change(0.20)

    passed = bool(
        np.allclose(
            monitor.rollback_gains,
            gain_b,
            atol=GAIN_MATCH_TOL,
            rtol=0.0
        )
    )

    print("\nROLLBACK TRACKING TEST")
    print("Expected rollback:", gain_b)
    print("Actual rollback:", monitor.rollback_gains)
    print("Result:", "PASS" if passed else "FAIL")

    return passed


def main():

    print("=" * 65)
    print("CASGS-RV REFINED RUNTIME SAFETY TEST")
    print("=" * 65)

    rollback_passed = test_rollback_tracking()

    summaries = []
    audit_logs = []

    # Test all nine original disturbances
    # with the verified startup controller.

    for scenario in get_scenarios():

        print("\nScenario:", scenario.name)

        result = simulate_protected(
            scenario=scenario,
            gate3_result=None
        )

        metrics = evaluate(result)

        summaries.append({
            "scenario": scenario.name,
            "test_type": "Disturbance",
            "tripped": result["tripped"],
            "safe": metrics["safe"],
            "constraint_violations":
                metrics["constraint_violations"],
            "max_deviation_v":
                metrics["max_deviation_v"],
            "final_safety_state":
                result["final_safety_state"],
            "ai_locked": result["ai_locked"],
            "test_passed": bool(
                not result["tripped"]
                and metrics["safe"]
            )
        })

        print("Tripped:", result["tripped"])
        print("Safe:", metrics["safe"])
        print(
            "Final state:",
            result["final_safety_state"]
        )

        for record in result["runtime_history"]:

            audit_logs.append({
                "scenario": scenario.name,
                **record
            })

    # Inject independent safety faults.

    nominal = replace(
        get_scenarios()[0],
        duration=0.80,
        load_step_time=0.50
    )

    fault_types = [
        "ai_failure",
        "sensor_failure",
        "sensor_nan",
        "sensor_bias"
    ]

    for fault in fault_types:

        print("\nFault test:", fault)

        result = simulate_protected(
            scenario=nominal,
            gate3_result=None,
            fault_type=fault,
            fault_time=0.30
        )

        metrics = evaluate(result)

        if fault == "ai_failure":

            passed = bool(
                result["ai_locked"]
                and not result["tripped"]
                and metrics["safe"]
            )

        elif fault in (
            "sensor_failure",
            "sensor_nan"
        ):

            passed = bool(
                result["tripped"]
                and result["ai_locked"]
            )

        else:

            # Sensor bias detection needs
            # separate validation. A bias
            # is not necessarily detected
            # by the existing monitor.

            passed = None

        summaries.append({
            "scenario": fault,
            "test_type": "Fault injection",
            "tripped": result["tripped"],
            "safe": metrics["safe"],
            "constraint_violations":
                metrics["constraint_violations"],
            "max_deviation_v":
                metrics["max_deviation_v"],
            "final_safety_state":
                result["final_safety_state"],
            "ai_locked": result["ai_locked"],
            "test_passed": passed
        })

        for record in result["runtime_history"]:

            audit_logs.append({
                "scenario": fault,
                **record
            })

        print("Tripped:", result["tripped"])
        print("AI locked:", result["ai_locked"])
        print("Test passed:", passed)

    summary = pd.DataFrame(summaries)

    summary.to_csv(
        OUTPUT_DIR / "runtime_summary.csv",
        index=False
    )

    pd.DataFrame(
        audit_logs,
        columns=[
            "scenario",
            "time_s",
            "state",
            "action",
            "reason",
            "active_kp",
            "active_ki",
            "rollback_kp",
            "rollback_ki",
            "ai_locked"
        ]
    ).to_csv(
        OUTPUT_DIR / "runtime_audit.csv",
        index=False
    )

    pd.DataFrame([{
        "test": "Rollback target tracking",
        "passed": rollback_passed
    }]).to_csv(
        OUTPUT_DIR / "rollback_test.csv",
        index=False
    )

    print("\n" + "=" * 65)
    print("REFINED RUNTIME SAFETY REPORT")
    print("=" * 65)

    print(summary.to_string(index=False))

    print("\nRollback tracking:", rollback_passed)

    print(
        "\nRefined runtime safety testing completed."
    )


if __name__ == "__main__":
    main()
