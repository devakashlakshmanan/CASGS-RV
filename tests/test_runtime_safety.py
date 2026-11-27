
from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    V_TRIP_MIN,
    V_TRIP_MAX,
    KP_BASE,
    KI_BASE,
    DT
)

from casgs_rv.control.controller import PIController

from casgs_rv.deployment.gain_deployment import (
    GainDeploymentManager
)

from casgs_rv.safety.runtime_monitor import (
    RuntimeSafetyMonitor
)

from casgs_rv.verification.gate3 import Gate3Result

from casgs_rv.plant.disturbances import (
    DisturbanceScenario,
    get_scenarios
)

from casgs_rv.simulation.protected_simulation import (
    simulate_protected
)

from casgs_rv.evaluation.metrics import evaluate


def run_functional_tests():

    records = []

    def passed(name):

        print(name, ": PASS")

        records.append({

            "test": name,

            "status": "PASS"

        })

    with TemporaryDirectory() as temp:

        fixture_path = (
            Path(temp) / "synthetic_gains.csv"
        )

        # Synthetic software test fixture.
        # Not an actual safety-certified region.

        pd.DataFrame({

            "kp": [1.0, 1.04, 1.08],

            "ki": [250.0, 265.0, 280.0],

            "globally_safe": [
                True, True, True
            ]

        }).to_csv(
            fixture_path,
            index=False
        )

        def build_system():

            controller = PIController()

            controller.reset(
                initial_current=7.5
            )

            manager = GainDeploymentManager(

                controller,

                safe_gain_path=fixture_path

            )

            monitor = RuntimeSafetyMonitor(
                manager
            )

            return controller, manager, monitor

        # ==================================
        # Test 1: Normal operation
        # ==================================

        c, m, s = build_system()

        for t in np.arange(
            0.0, 0.15, DT
        ):

            s.update(

                t,

                voltage=800.0,

                current=7.5,

                measured_voltage=800.0

            )

        assert s.state == "NORMAL"

        assert not s.tripped

        passed("Normal operation")

        # ==================================
        # Test 2: Hard voltage protection
        # ==================================

        c, m, s = build_system()

        s.update(

            0.0,

            voltage=710.0,

            current=7.5,

            measured_voltage=710.0

        )

        assert s.tripped

        passed("Hard voltage trip")

        # ==================================
        # Test 3: Overcurrent protection
        # ==================================

        c, m, s = build_system()

        s.update(

            0.0,

            voltage=800.0,

            current=50.0,

            measured_voltage=800.0

        )

        assert s.tripped

        passed("Overcurrent trip")

        # ==================================
        # Test 4: Invalid sensor value
        # ==================================

        c, m, s = build_system()

        s.update(

            0.0,

            voltage=800.0,

            current=7.5,

            measured_voltage=np.nan

        )

        assert s.tripped

        passed("Invalid sensor trip")

        # ==================================
        # Test 5: Short voltage disturbance
        # ==================================

        c, m, s = build_system()

        for t in np.arange(
            0.0, 0.003, DT
        ):

            s.update(

                t,

                voltage=750.0,

                current=7.5,

                measured_voltage=750.0

            )

        s.update(

            0.004,

            voltage=800.0,

            current=7.5,

            measured_voltage=800.0

        )

        assert s.state == "NORMAL"

        passed("Short disturbance tolerance")

        # ==================================
        # Test 6: Persistent violation
        # ==================================

        c, m, s = build_system()

        for t in np.arange(
            0.0, 0.010, DT
        ):

            s.update(

                t,

                voltage=750.0,

                current=7.5,

                measured_voltage=750.0

            )

        assert s.state == "ROLLBACK"

        assert s.ai_locked

        passed("Persistent violation detection")

        # ==================================
        # Test 7: Oscillation detection
        # ==================================

        c, m, s = build_system()

        for t in np.arange(
            0.0, 0.060, DT
        ):

            voltage = (

                800.0

                + 15.0 * np.sin(
                    2 * np.pi * 100 * t
                )

            )

            s.update(

                t,

                voltage=voltage,

                current=7.5,

                measured_voltage=voltage

            )

        assert s.ai_locked

        passed("Oscillation detection")

        # ==================================
        # Test 8: Successful rollback
        # ==================================

        c, m, s = build_system()

        # Simulate a previously applied
        # synthetic gain configuration.

        c.set_gains_bumpless(

            1.08,

            280.0,

            measured_voltage=800.0

        )

        for t in np.arange(
            0.0, 0.010, DT
        ):

            s.update(

                t,

                voltage=750.0,

                current=7.5,

                measured_voltage=750.0

            )

        assert s.state == "ROLLBACK"

        # Simulate restored healthy conditions.

        for t in np.arange(
            0.010, 0.190, DT
        ):

            s.update(

                t,

                voltage=800.0,

                current=7.5,

                measured_voltage=800.0

            )

            m.update(

                t,

                measured_voltage=800.0

            )

        assert np.isclose(c.kp, KP_BASE)

        assert np.isclose(c.ki, KI_BASE)

        assert s.state == "RECOVERED"

        assert s.ai_locked

        passed("Rate-limited rollback recovery")

        # ==================================
        # Test 9: Failed recovery
        # ==================================

        c, m, s = build_system()

        for t in np.arange(
            0.0, 0.50, DT
        ):

            s.update(

                t,

                voltage=750.0,

                current=7.5,

                measured_voltage=750.0

            )

            if s.tripped:

                break

        assert s.tripped

        passed("Failed recovery protective trip")

        # ==================================
        # Test 10: Sensor health failure
        # ==================================

        c, m, s = build_system()

        s.update(

            0.0,

            voltage=800.0,

            current=7.5,

            measured_voltage=800.0,

            sensor_healthy=False

        )

        assert s.tripped

        passed("Sensor health failure")

    return pd.DataFrame(records)


def load_actual_approval():

    path = Path(
        "results/gate3_ai_results.csv"
    )

    if not path.exists():

        return None, None

    df = pd.read_csv(path)

    required = {

        "decision",

        "passed",

        "kp",

        "ki",

        "scenario"

    }

    if not required.issubset(df.columns):

        return None, None

    approved = df.loc[

        df["decision"].eq("APPROVE")

        & df["passed"]
        .astype(str)
        .str.lower()
        .eq("true")

    ].dropna(
        subset=["kp", "ki"]
    )

    scenarios = {

        s.name: s

        for s in get_scenarios()

    }

    for row in approved.itertuples():

        if row.scenario not in scenarios:

            continue

        scenario = replace(

            scenarios[row.scenario],

            duration=0.80,

            load_step_time=0.50,

            grid_sag_start=0.55

        )

        result = Gate3Result(

            decision="APPROVE",

            passed=True,

            kp=float(row.kp),

            ki=float(row.ki),

            reason="Historical Gate 3 test approval."

        )

        return result, scenario

    return None, None


def main():

    output_dir = Path("results")

    output_dir.mkdir(exist_ok=True)

    print("=" * 60)

    print("CASGS-RV RUNTIME SAFETY TESTS")

    print("=" * 60)

    functional_results = (
        run_functional_tests()
    )

    functional_results.to_csv(

        output_dir
        / "runtime_functional_tests.csv",

        index=False

    )

    approval, scenario = (
        load_actual_approval()
    )

    actual_approval = approval is not None

    if scenario is None:

        scenario = DisturbanceScenario(

            name="Baseline Safety Scenario",

            initial_load=3000,

            final_load=6000,

            load_step_time=0.50,

            duration=0.80

        )

    print(
        "\nActual AI approval available:",
        actual_approval
    )

    # ======================================
    # Integrated plant simulation tests
    # ======================================

    tests = [

        ("Normal Operation", None),

        ("AI Failure", "ai_failure"),

        ("Sensor Failure", "sensor_failure"),

        ("Invalid Sensor", "sensor_nan"),

        ("Sensor Bias", "sensor_bias")

    ]

    all_results = []

    all_logs = []

    deployment_logs = []

    summary = []

    for name, fault in tests:

        print("\nExecuting:", name)

        result = simulate_protected(

            scenario=replace(
                scenario,
                name=name
            ),

            gate3_result=approval,

            deployment_time=0.10,

            fault_type=fault,

            fault_time=0.40

        )

        metrics = evaluate(result)

        all_results.append(result)

        summary.append({

            "test": name,

            "fault_type": fault,

            "actual_ai_approval":
                actual_approval,

            "final_state":
                result["final_safety_state"],

            "ai_locked":
                result["ai_locked"],

            "trip_time_s":
                result["trip_time"],

            **metrics

        })

        for record in result["runtime_history"]:

            all_logs.append({

                "test": name,

                **record

            })

        for record in result["deployment_history"]:

            deployment_logs.append({

                "test": name,

                **record

            })

        print(

            "Final safety state:",

            result["final_safety_state"]

        )

        print(

            "AI locked:",

            result["ai_locked"]

        )

        print(

            "Plant tripped:",

            result["tripped"]

        )

        # Verify injected critical faults
        # when the simulation reaches them.

        fault_reached = bool(

            result["time"][-1]

            >= result["fault_time"] - DT

        )

        if fault_reached:

            if fault in (
                "sensor_failure",
                "sensor_nan"
            ):

                assert result["tripped"]

            if fault == "ai_failure":

                assert result["ai_locked"]

    summary_df = pd.DataFrame(summary)

    summary_df.to_csv(

        output_dir
        / "runtime_safety_summary.csv",

        index=False

    )

    pd.DataFrame(all_logs).to_csv(

        output_dir
        / "runtime_safety_log.csv",

        index=False

    )

    pd.DataFrame(deployment_logs).to_csv(

        output_dir
        / "runtime_deployment_log.csv",

        index=False

    )

    # ======================================
    # Graph 1: Voltage protection responses
    # ======================================

    fig, axes = plt.subplots(

        len(all_results),

        1,

        figsize=(12, 15)

    )

    for ax, result in zip(
        axes,
        all_results
    ):

        ax.plot(

            result["time"] * 1000,

            result["voltage"],

            label="Actual DC-link voltage"

        )

        ax.axhline(

            V_REF,

            color="gray",

            linestyle="--"

        )

        for limit in [V_MIN, V_MAX]:

            ax.axhline(

                limit,

                color="orange",

                linestyle=":"

            )

        for limit in [
            V_TRIP_MIN,
            V_TRIP_MAX
        ]:

            ax.axhline(

                limit,

                color="red",

                linestyle=":"

            )

        if result["fault_type"] is not None:

            ax.axvline(

                result["fault_time"] * 1000,

                color="purple",

                linestyle="--",

                label="Fault injection"

            )

        if result["tripped"]:

            ax.axvline(

                result["trip_time"] * 1000,

                color="red",

                label="Protective trip"

            )

        ax.set_title(

            result["scenario"]

            + " | "

            + result["final_safety_state"]

        )

        ax.set_ylabel("Voltage (V)")

        ax.set_xlabel("Time (ms)")

        ax.grid(True, alpha=0.3)

        ax.legend(loc="best")

    fig.tight_layout()

    fig.savefig(

        output_dir
        / "runtime_safety_responses.png",

        dpi=150

    )

    # ======================================
    # Graph 2: Runtime safety states
    # ======================================

    state_codes = {

        "NORMAL": 0,

        "ROLLBACK": 1,

        "FALLBACK": 2,

        "RECOVERED": 3,

        "TRIPPED": 4

    }

    fig2, axes2 = plt.subplots(

        len(all_results),

        1,

        figsize=(12, 13)

    )

    for ax, result in zip(
        axes2,
        all_results
    ):

        codes = [

            state_codes[state]

            for state
            in result["safety_states"]

        ]

        ax.step(

            result["time"] * 1000,

            codes,

            where="post"

        )

        ax.set_yticks(
            list(state_codes.values())
        )

        ax.set_yticklabels(
            list(state_codes.keys())
        )

        ax.set_title(
            result["scenario"]
        )

        ax.set_xlabel("Time (ms)")

        ax.grid(True, alpha=0.3)

    fig2.tight_layout()

    fig2.savefig(

        output_dir
        / "runtime_safety_states.png",

        dpi=150

    )

    print("\n" + "=" * 60)

    print("RUNTIME SAFETY SUMMARY")

    print("=" * 60)

    print(

        "Functional tests passed:",

        len(functional_results),

        "/ 10"

    )

    print(

        summary_df[[

            "test",

            "final_state",

            "ai_locked",

            "tripped"

        ]].to_string(index=False)

    )

    print(

        "\nRuntime safety testing completed."

    )

    plt.show()


if __name__ == "__main__":

    main()
