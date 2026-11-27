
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
    KP_BASE,
    KI_BASE,
    KP_MAX,
    KP_RATE_LIMIT,
    KI_RATE_LIMIT,
    GAIN_UPDATE_INTERVAL_S,
    BUMPLESS_TOL_A
)

from casgs_rv.control.controller import PIController

from casgs_rv.deployment.gain_deployment import (
    GainDeploymentManager
)

from casgs_rv.verification.gate3 import Gate3Result

from casgs_rv.plant.disturbances import (
    DisturbanceScenario,
    get_scenarios
)

from casgs_rv.simulation.simulation import simulate

from casgs_rv.simulation.adaptive_simulation import (
    simulate_adaptive
)

from casgs_rv.evaluation.metrics import evaluate


def run_functional_tests():

    print("=" * 65)

    print("GAIN DEPLOYMENT FUNCTIONAL TESTS")

    print("=" * 65)

    records = []

    def passed(name):

        records.append({
            "test": name,
            "status": "PASS"
        })

        print(name, ": PASS")

    # ======================================
    # Test 1: Bumpless transfer
    # ======================================

    controller = PIController()

    controller.reset(
        initial_current=15.0
    )

    transfer = controller.set_gains_bumpless(
        new_kp=1.5,
        new_ki=350.0,
        measured_voltage=795.0
    )

    assert (
        transfer["output_jump_a"]
        <= BUMPLESS_TOL_A
    )

    passed("Bumpless transfer")

    # ======================================
    # Test 2: Gain boundary rejection
    # ======================================

    previous_gains = (
        controller.kp,
        controller.ki
    )

    try:

        controller.set_gains_bumpless(
            new_kp=KP_MAX + 1.0,
            new_ki=350.0,
            measured_voltage=795.0
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Invalid gain was accepted."
        )

    assert previous_gains == (
        controller.kp,
        controller.ki
    )

    passed("Independent gain boundary rejection")

    # ======================================
    # Synthetic deployment fixture
    # ======================================

    # These points are ONLY for software tests.
    # They are not actual verified safe gains.

    with TemporaryDirectory() as temp:

        fixture_path = (
            Path(temp) / "synthetic_gains.csv"
        )

        fixture = pd.DataFrame({

            "kp": [1.0, 1.04, 1.08, 1.5],

            "ki": [250.0, 265.0, 280.0, 400.0],

            "globally_safe": [
                True, True, True, True
            ]

        })

        fixture.to_csv(
            fixture_path,
            index=False
        )

        controller = PIController()

        manager = GainDeploymentManager(
            controller,
            safe_gain_path=fixture_path
        )

        approval = Gate3Result(
            decision="APPROVE",
            passed=True,
            kp=1.08,
            ki=280.0,
            reason="Synthetic functional test."
        )

        rejection = replace(
            approval,
            decision="HOLD",
            passed=False
        )

        # Test 3: Rejected recommendation

        result = manager.request_deployment(
            rejection,
            t=0.0
        )

        assert result["decision"] == "HOLD"

        assert controller.kp == KP_BASE

        assert controller.ki == KI_BASE

        passed("Rejected recommendation retained gains")

        # Test 4: Unverified candidate

        unverified = replace(
            approval,
            kp=1.06,
            ki=275.0
        )

        result = manager.request_deployment(
            unverified,
            t=0.0
        )

        assert result["decision"] == "HOLD"

        passed("Unverified gain rejection")

        # Test 5: Disconnected transition path

        disconnected = replace(
            approval,
            kp=1.5,
            ki=400.0
        )

        result = manager.request_deployment(
            disconnected,
            t=0.0
        )

        assert result["decision"] == "HOLD"

        passed("Disconnected transition rejection")

        # Test 6: Valid transition path

        result = manager.request_deployment(
            approval,
            t=0.0
        )

        assert result["decision"] == "QUEUED"

        previous_kp = controller.kp
        previous_ki = controller.ki

        for t in np.arange(
            0.0,
            0.20,
            0.001
        ):

            manager.update(
                t=t,
                measured_voltage=V_REF
            )

            assert (
                abs(controller.kp - previous_kp)
                <= KP_RATE_LIMIT
                * GAIN_UPDATE_INTERVAL_S
                + 1e-8
            )

            assert (
                abs(controller.ki - previous_ki)
                <= KI_RATE_LIMIT
                * GAIN_UPDATE_INTERVAL_S
                + 1e-8
            )

            previous_kp = controller.kp
            previous_ki = controller.ki

        assert manager.state == "COMPLETE"

        assert np.isclose(
            controller.kp,
            approval.kp
        )

        assert np.isclose(
            controller.ki,
            approval.ki
        )

        passed("Rate-limited deployment completed")

        # Test 7: Sensor fault during deployment

        controller = PIController()

        manager = GainDeploymentManager(
            controller,
            safe_gain_path=fixture_path
        )

        manager.request_deployment(
            approval,
            t=0.0
        )

        manager.update(
            t=0.01,
            measured_voltage=V_REF,
            sensor_healthy=False
        )

        assert manager.state == "HOLD"

        assert not manager.pending_path

        assert controller.kp == KP_BASE

        assert controller.ki == KI_BASE

        passed("Sensor fault stopped deployment")

        # Test 8: Pause during voltage disturbance

        controller = PIController()

        manager = GainDeploymentManager(
            controller,
            safe_gain_path=fixture_path
        )

        manager.request_deployment(
            approval,
            t=0.0
        )

        for t in np.arange(
            0.0,
            0.10,
            0.001
        ):

            manager.update(
                t=t,
                measured_voltage=770.0
            )

        assert controller.kp == KP_BASE

        assert controller.ki == KI_BASE

        passed("Deployment paused during disturbance")

    return pd.DataFrame(records)


def main():

    output_dir = Path("results")

    output_dir.mkdir(exist_ok=True)

    functional_results = run_functional_tests()

    functional_results.to_csv(
        output_dir / "deployment_functional_tests.csv",
        index=False
    )

    print("\n" + "=" * 65)

    print("ACTUAL AI GAIN DEPLOYMENT TEST")

    print("=" * 65)

    # Default scenario for HOLD testing

    scenario = DisturbanceScenario(
        name="Deployment HOLD Test",
        initial_load=3000,
        final_load=6000,
        duration=0.60
    )

    gate3_result = Gate3Result(
        decision="HOLD",
        passed=False,
        kp=KP_BASE,
        ki=KI_BASE,
        reason="No actual approved candidate available."
    )

    gate3_path = (
        output_dir / "gate3_ai_results.csv"
    )

    actual_approval = False

    # Load actual Gate 3 integration results

    if gate3_path.exists():

        df = pd.read_csv(gate3_path)

        required = {
            "decision",
            "scenario",
            "kp",
            "ki",
            "passed"
        }

        if required.issubset(df.columns):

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

                original = scenarios[
                    row.scenario
                ]

                # Separate deployment experiment
                # following the recorded event.

                scenario = replace(
                    original,
                    duration=0.80,
                    load_step_time=0.50,
                    grid_sag_start=0.55
                )

                gate3_result = Gate3Result(

                    decision="APPROVE",

                    passed=True,

                    kp=float(row.kp),

                    ki=float(row.ki),

                    reason=(
                        "Loaded from previous "
                        "Gate 3 integration test."
                    )

                )

                actual_approval = True

                break

    if actual_approval:

        print("Actual approved candidate found.")

        print("Kp:", gate3_result.kp)

        print("Ki:", gate3_result.ki)

    else:

        print(
            "No actual approved candidate."
        )

        print(
            "Executing HOLD behaviour test."
        )

    # Fixed PI reference

    baseline = simulate(
        kp=KP_BASE,
        ki=KI_BASE,
        scenario=scenario
    )

    # Adaptive PI deployment

    adaptive = simulate_adaptive(

        scenario=scenario,

        gate3_result=gate3_result,

        deployment_time=0.10

    )

    baseline_metrics = evaluate(
        baseline
    )

    adaptive_metrics = evaluate(
        adaptive
    )

    # Save comparison

    comparison = pd.DataFrame([

        {
            "method": "Fixed PI",
            **baseline_metrics
        },

        {
            "method": "CASGS-RV Deployment",
            **adaptive_metrics
        }

    ])

    comparison.to_csv(
        output_dir / "deployment_comparison.csv",
        index=False
    )

    history = pd.DataFrame(
        adaptive["deployment_history"]
    )

    history.to_csv(
        output_dir / "gain_deployment_log.csv",
        index=False
    )

    waveform_data = pd.DataFrame({

        "time_s": adaptive["time"],

        "voltage_v": adaptive["voltage"],

        "current_a": adaptive["current"],

        "current_ref_a": adaptive["current_ref"],

        "kp": adaptive["kp_history"],

        "ki": adaptive["ki_history"],

        "load_w": adaptive["load"]

    })

    waveform_data.to_csv(
        output_dir / "adaptive_waveforms.csv",
        index=False
    )

    # Verify HOLD behaviour

    if not actual_approval:

        assert np.allclose(
            adaptive["kp_history"],
            KP_BASE
        )

        assert np.allclose(
            adaptive["ki_history"],
            KI_BASE
        )

        assert np.array_equal(
            baseline["time"],
            adaptive["time"]
        )

        assert np.allclose(
            baseline["voltage"],
            adaptive["voltage"],
            atol=1e-8,
            rtol=0.0
        )

    # ======================================
    # Plot adaptive simulation results
    # ======================================

    fig, axes = plt.subplots(
        5,
        1,
        figsize=(12, 13),
        sharex=True
    )

    t = adaptive["time"] * 1000

    axes[0].plot(
        baseline["time"] * 1000,
        baseline["voltage"],
        "--",
        label="Fixed PI"
    )

    axes[0].plot(
        t,
        adaptive["voltage"],
        label="Adaptive PI"
    )

    axes[0].axhline(
        V_REF,
        color="gray",
        linestyle=":"
    )

    axes[0].axhline(
        V_MIN,
        color="red",
        linestyle=":"
    )

    axes[0].axhline(
        V_MAX,
        color="red",
        linestyle=":"
    )

    axes[0].set_ylabel("Voltage (V)")

    axes[0].legend()

    axes[1].plot(
        t,
        adaptive["current"],
        label="Actual current"
    )

    axes[1].plot(
        t,
        adaptive["current_ref"],
        "--",
        label="Current reference"
    )

    axes[1].set_ylabel("Current (A)")

    axes[1].legend()

    axes[2].step(
        t,
        adaptive["kp_history"],
        where="post"
    )

    axes[2].set_ylabel("Kp")

    axes[3].step(
        t,
        adaptive["ki_history"],
        where="post"
    )

    axes[3].set_ylabel("Ki")

    axes[4].plot(
        t,
        adaptive["load"] / 1000
    )

    axes[4].set_ylabel("Load (kW)")

    axes[4].set_xlabel("Time (ms)")

    for ax in axes:

        ax.axvline(
            adaptive["deployment_time"] * 1000,
            color="orange",
            linestyle=":"
        )

        ax.grid(
            True,
            alpha=0.3
        )

    fig.suptitle(
        "CASGS-RV - Online Gain Deployment"
    )

    fig.tight_layout()

    fig.savefig(
        output_dir / "adaptive_gain_deployment.png",
        dpi=150
    )

    # ======================================
    # Final summary
    # ======================================

    print("\n" + "=" * 65)

    print("GAIN DEPLOYMENT SUMMARY")

    print("=" * 65)

    print(
        "Functional tests passed:",
        len(functional_results),
        "/ 8"
    )

    print(
        "Actual Gate 3 approval:",
        actual_approval
    )

    print(
        "Deployment state:",
        adaptive["deployment_state"]
    )

    print(
        "Initial Kp:",
        adaptive["initial_kp"]
    )

    print(
        "Final Kp:",
        adaptive["kp"]
    )

    print(
        "Initial Ki:",
        adaptive["initial_ki"]
    )

    print(
        "Final Ki:",
        adaptive["ki"]
    )

    print(
        "Plant tripped:",
        adaptive["tripped"]
    )

    if not history.empty:

        print(
            "\nDeployment decisions:"
        )

        print(
            history.to_string(index=False)
        )

    print(
        "\nPerformance comparison:"
    )

    print(

        comparison[[

            "method",

            "iae",

            "max_deviation_v",

            "settling_time_ms",

            "constraint_violations",

            "tripped"

        ]].to_string(index=False)

    )

    print(
        "\nGain deployment test completed."
    )

    plt.show()


if __name__ == "__main__":

    main()
