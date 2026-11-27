
from pathlib import Path
from dataclasses import replace

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    C_NOMINAL,
    STARTUP_KP,
    STARTUP_KI,
    RLS_WINDOW_S,
    RLS_REFINED_STRIDE_S,
    RLS_VALIDATION_SEEDS,
    RLS_VALIDATION_DELAYS,
    RLS_TEST_ERROR_LIMIT,
    RLS_MAX_ESTIMATE_AGE_S,
    RLS_ROBUST_OUTPUT_DIR
)

from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.simulation import simulate

from casgs_rv.estimation.noise_robust_rls import (
    estimate_from_measurements
)


OUTPUT_DIR = Path(
    RLS_ROBUST_OUTPUT_DIR
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def build_scenarios():

    scenarios = []

    for factor in [0.7, 1.0, 1.3]:

        for noise in [0.0, 0.5]:

            for delay in RLS_VALIDATION_DELAYS:

                for seed in RLS_VALIDATION_SEEDS:

                    # Clean measurements are
                    # deterministic. Avoid
                    # unnecessary duplicate runs.

                    if (
                        noise == 0
                        and seed != RLS_VALIDATION_SEEDS[0]
                    ):

                        continue

                    scenarios.append(

                        DisturbanceScenario(

                            name=(
                                f"C{factor:.1f}_"
                                f"N{noise}_"
                                f"D{delay}_"
                                f"S{seed}"
                            ),

                            initial_load=6000,

                            final_load=18000,

                            load_step_time=0.05,

                            load_ramp_time=0.001,

                            capacitance=(
                                factor * C_NOMINAL
                            ),

                            noise_std=noise,

                            sensor_delay=delay,

                            seed=seed,

                            duration=0.30

                        )

                    )

    return scenarios


def evaluate_estimator(
    result,
    scenario,
    method,
    stride
):

    estimator, history, age = (
        estimate_from_measurements(

            result=result,

            sensor_delay_s=(
                scenario.sensor_delay
            ),

            stride_s=stride

        )
    )

    actual_c = scenario.capacitance

    estimated_c = estimator.capacitance

    error_pct = (

        abs(estimated_c - actual_c)

        / actual_c

    ) * 100

    fresh = bool(
        age <= RLS_MAX_ESTIMATE_AGE_S
    )

    passed = bool(

        estimator.converged

        and fresh

        and not result["tripped"]

        and error_pct <= (
            RLS_TEST_ERROR_LIMIT * 100
        )

    )

    record = {

        "scenario": scenario.name,

        "method": method,

        "actual_capacitance_mf":
            actual_c * 1000,

        "estimated_capacitance_mf":
            estimated_c * 1000,

        "error_pct": error_pct,

        "noise_std_v":
            scenario.noise_std,

        "sensor_delay_s":
            scenario.sensor_delay,

        "seed": scenario.seed,

        "accepted_updates":
            estimator.update_count,

        "covariance":
            estimator.covariance,

        "converged":
            estimator.converged,

        "estimate_age_s": age,

        "fresh": fresh,

        "tripped": result["tripped"],

        "test_passed": passed

    }

    history["scenario"] = scenario.name

    history["method"] = method

    return record, history


def test_insufficient_excitation():

    records = []

    for noise in [0.0, 0.5]:

        for seed in RLS_VALIDATION_SEEDS:

            scenario = DisturbanceScenario(

                name="Steady State",

                initial_load=6000,

                final_load=6000,

                capacitance=0.7 * C_NOMINAL,

                noise_std=noise,

                seed=seed,

                duration=0.30

            )

            result = simulate(

                kp=STARTUP_KP,

                ki=STARTUP_KI,

                scenario=scenario

            )

            for method, stride in [

                ("Original", RLS_WINDOW_S),

                ("Noise-Robust", RLS_REFINED_STRIDE_S)

            ]:

                estimator, _, age = (
                    estimate_from_measurements(

                        result,

                        sensor_delay_s=0.0,

                        stride_s=stride

                    )
                )

                records.append({

                    "method": method,

                    "noise_std_v": noise,

                    "seed": seed,

                    "accepted_updates":
                        estimator.update_count,

                    "converged":
                        estimator.converged,

                    "expected_decision": "HOLD",

                    "test_passed": bool(
                        not estimator.converged
                    )

                })

    return pd.DataFrame(records)


def main():

    print("=" * 65)

    print("CASGS-RV REFINED RLS VALIDATION")

    print("=" * 65)

    scenarios = build_scenarios()

    summaries = []

    histories = []

    for index, scenario in enumerate(
        scenarios,
        start=1
    ):

        print(
            f"\n[{index}/{len(scenarios)}] "
            f"{scenario.name}"
        )

        result = simulate(

            kp=STARTUP_KP,

            ki=STARTUP_KI,

            scenario=scenario

        )

        methods = [

            (
                "Original",
                RLS_WINDOW_S
            ),

            (
                "Noise-Robust",
                RLS_REFINED_STRIDE_S
            )

        ]

        for method, stride in methods:

            record, history = (
                evaluate_estimator(

                    result,

                    scenario,

                    method,

                    stride

                )
            )

            summaries.append(record)

            histories.append(history)

            print(

                f"{method}: "

                f"Error={record['error_pct']:.3f}% | "

                f"Updates={record['accepted_updates']} | "

                f"Converged={record['converged']} | "

                f"Pass={record['test_passed']}"

            )

    summary = pd.DataFrame(summaries)

    history = pd.concat(
        histories,
        ignore_index=True
    )

    excitation = (
        test_insufficient_excitation()
    )

    comparison = summary.groupby(
        "method"
    ).agg(

        total_tests=(
            "scenario", "count"
        ),

        converged_tests=(
            "converged", "sum"
        ),

        passed_tests=(
            "test_passed", "sum"
        ),

        mean_error_pct=(
            "error_pct", "mean"
        ),

        max_error_pct=(
            "error_pct", "max"
        ),

        mean_accepted_updates=(
            "accepted_updates", "mean"
        )

    ).reset_index()

    comparison["pass_rate_pct"] = (

        comparison["passed_tests"]

        / comparison["total_tests"]

        * 100

    )

    summary.to_csv(

        OUTPUT_DIR / "rls_validation_summary.csv",

        index=False

    )

    history.to_csv(

        OUTPUT_DIR / "rls_validation_history.csv",

        index=False

    )

    comparison.to_csv(

        OUTPUT_DIR / "rls_method_comparison.csv",

        index=False

    )

    excitation.to_csv(

        OUTPUT_DIR / "rls_excitation_tests.csv",

        index=False

    )

    # Generate comparison plots.

    fig, ax = plt.subplots(
        figsize=(8, 5)
    )

    ax.bar(

        comparison["method"],

        comparison["pass_rate_pct"]

    )

    ax.set_ylim(0, 105)

    ax.set_ylabel("Validation pass rate (%)")

    ax.set_title("RLS Windowing Comparison")

    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR / "rls_pass_rate.png",

        dpi=150

    )

    plt.close(fig)

    fig, ax = plt.subplots(
        figsize=(8, 5)
    )

    ax.bar(

        comparison["method"],

        comparison["mean_error_pct"]

    )

    ax.set_ylabel(
        "Mean capacitance estimation error (%)"
    )

    ax.set_title(
        "RLS Estimation Error Comparison"
    )

    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR / "rls_error_comparison.png",

        dpi=150

    )

    plt.close(fig)

    print("\n" + "=" * 65)

    print("RLS METHOD COMPARISON")

    print("=" * 65)

    print(
        comparison.to_string(index=False)
    )

    print("\nINSUFFICIENT EXCITATION TESTS")

    print(
        excitation.to_string(index=False)
    )

    if not excitation["test_passed"].all():

        print(
            "\nWARNING: Unsupported convergence "
            "detected. Do not integrate into Gate 3."
        )

    print(
        "\nNoise-robust RLS validation completed."
    )


if __name__ == "__main__":

    main()
