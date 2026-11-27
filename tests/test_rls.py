
from pathlib import Path
from dataclasses import asdict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    C_NOMINAL,
    KP_BASE,
    KI_BASE,
    RLS_WINDOW_S,
    RLS_TEST_ERROR_LIMIT
)

from casgs_rv.plant.disturbances import DisturbanceScenario

from casgs_rv.simulation.simulation import simulate

from casgs_rv.estimation.rls_estimator import CapacitanceRLS


def get_rls_scenarios():

    scenarios = []

    for factor in [0.70, 1.00, 1.30]:

        for noise in [0.0, 0.5]:

            scenarios.append(

                DisturbanceScenario(

                    name=(
                        f"C={factor * 100:.0f}% "
                        f"Noise={noise}V"
                    ),

                    initial_load=6000,

                    final_load=18000,

                    load_step_time=0.05,

                    load_ramp_time=0.001,

                    capacitance=(
                        factor * C_NOMINAL
                    ),

                    noise_std=noise,

                    sensor_delay=0.0,

                    duration=0.30

                )

            )

    scenarios.append(

        DisturbanceScenario(

            name="Steady State",

            initial_load=6000,

            final_load=6000,

            capacitance=0.70 * C_NOMINAL,

            noise_std=0.0,

            duration=0.30

        )

    )

    return scenarios


def run_estimation(result):

    estimator = CapacitanceRLS()

    time = result["time"]

    measured_voltage = result[
        "measured_voltage"
    ]

    current = result["current"]

    load = result["load"]

    dt = time[1] - time[0]

    window_steps = max(

        2,

        int(round(RLS_WINDOW_S / dt))

    )

    records = []

    # Process completed measurement windows
    # in chronological order.
    for end in range(

        window_steps,

        len(time),

        window_steps

    ):

        start = end - window_steps

        measurement = slice(

            start,

            end + 1

        )

        estimate = estimator.update(

            time=time[measurement],

            voltage=measured_voltage[measurement],

            current=current[measurement],

            load_power=load[measurement]

        )

        records.append({

            "time_s": time[end],

            **asdict(estimate)

        })

    return estimator, pd.DataFrame(records)


def main():

    output_dir = Path("results")

    output_dir.mkdir(exist_ok=True)

    scenarios = get_rls_scenarios()

    summaries = []

    all_records = []

    print("=" * 65)

    print("CASGS-RV - RLS Capacitance Estimation")

    print("=" * 65)

    fig, axes = plt.subplots(

        4,

        2,

        figsize=(14, 13)

    )

    axes = axes.flatten()

    for index, scenario in enumerate(scenarios):

        print("\n" + "-" * 55)

        print("Scenario:", scenario.name)

        result = simulate(

            kp=KP_BASE,

            ki=KI_BASE,

            scenario=scenario

        )

        estimator, records = run_estimation(

            result

        )

        actual_c = scenario.capacitance

        estimated_c = estimator.capacitance

        error_pct = (

            abs(estimated_c - actual_c)

            / actual_c

        ) * 100

        accuracy_pass = bool(

            estimator.converged

            and error_pct <= (

                RLS_TEST_ERROR_LIMIT * 100

            )

            and not result["tripped"]

        )

        print(

            f"Actual capacitance: "

            f"{actual_c * 1000:.4f} mF"

        )

        print(

            f"Estimated capacitance: "

            f"{estimated_c * 1000:.4f} mF"

        )

        print(

            f"Estimation error: "

            f"{error_pct:.2f}%"

        )

        print(

            "Accepted RLS updates:",

            estimator.update_count

        )

        print(

            "Converged:",

            estimator.converged

        )

        print(

            "Plant tripped:",

            result["tripped"]

        )

        if scenario.name == "Steady State":

            # Verify no unsupported estimation
            # occurs without sufficient excitation.
            passed = (

                estimator.update_count == 0

                and not estimator.converged

            )

            assert passed, (

                "Steady-state excitation test failed."

            )

            status = (

                "EXPECTED HOLD"

            )

        else:

            status = (

                "PASS"

                if accuracy_pass

                else "NOT VALIDATED"

            )

        print("Status:", status)

        summaries.append({

            "scenario": scenario.name,

            "actual_capacitance_mf":
                actual_c * 1000,

            "estimated_capacitance_mf":
                estimated_c * 1000,

            "error_pct": error_pct,

            "accepted_updates":
                estimator.update_count,

            "converged":
                estimator.converged,

            "tripped":
                result["tripped"],

            "status": status

        })

        if not records.empty:

            records["scenario"] = (

                scenario.name

            )

            records["actual_capacitance_f"] = (

                actual_c

            )

            all_records.append(records)

        # ----------------------------------
        # Capacitance estimation graph
        # ----------------------------------

        ax = axes[index]

        if not records.empty:

            ax.plot(

                records["time_s"] * 1000,

                records["capacitance_f"] * 1000,

                label="RLS estimate",

                linewidth=2

            )

        ax.axhline(

            actual_c * 1000,

            color="green",

            linestyle="--",

            label="Actual capacitance"

        )

        ax.axhline(

            C_NOMINAL * 1000,

            color="gray",

            linestyle=":",

            label="Initial estimate"

        )

        ax.axvline(

            scenario.load_step_time * 1000,

            color="orange",

            linestyle=":",

            label="Load step"

        )

        ax.set_title(

            f"{scenario.name} | {status}"

        )

        ax.set_xlabel("Time (ms)")

        ax.set_ylabel("Capacitance (mF)")

        ax.grid(True, alpha=0.3)

        ax.legend(fontsize=8)

    axes[-1].axis("off")

    fig.suptitle(

        "CASGS-RV - Online Capacitance Estimation",

        fontsize=16

    )

    fig.tight_layout()

    fig.savefig(

        output_dir / "rls_capacitance_estimation.png",

        dpi=150

    )

    # ======================================
    # Save estimation results
    # ======================================

    summary_df = pd.DataFrame(

        summaries

    )

    summary_df.to_csv(

        output_dir / "rls_summary.csv",

        index=False

    )

    if all_records:

        history_df = pd.concat(

            all_records,

            ignore_index=True

        )

    else:

        history_df = pd.DataFrame()

    history_df.to_csv(

        output_dir / "rls_estimation_history.csv",

        index=False

    )

    # ======================================
    # Estimation error comparison
    # ======================================

    identification_df = summary_df[

        summary_df["scenario"] != "Steady State"

    ]

    fig2, ax2 = plt.subplots(

        figsize=(12, 6)

    )

    colors = [

        "green" if s == "PASS"

        else "orange"

        for s in identification_df["status"]

    ]

    ax2.bar(

        identification_df["scenario"],

        identification_df["error_pct"],

        color=colors

    )

    ax2.axhline(

        RLS_TEST_ERROR_LIMIT * 100,

        color="red",

        linestyle="--",

        label="Test error limit"

    )

    ax2.set_ylabel(

        "Capacitance estimation error (%)"

    )

    ax2.set_title(

        "RLS Estimation Accuracy Comparison"

    )

    ax2.tick_params(

        axis="x",

        rotation=30

    )

    ax2.legend()

    ax2.grid(

        True,

        axis="y",

        alpha=0.3

    )

    fig2.tight_layout()

    fig2.savefig(

        output_dir / "rls_estimation_error.png",

        dpi=150

    )

    # ======================================
    # Final summary
    # ======================================

    print("\n" + "=" * 65)

    print("RLS ESTIMATION SUMMARY")

    print("=" * 65)

    print(

        summary_df.to_string(

            index=False

        )

    )

    print(

        "\nIdentification scenarios passed:",

        int(

            (identification_df["status"] == "PASS").sum()

        ),

        "/",

        len(identification_df)

    )

    print(

        "Insufficient excitation test passed."

    )

    print(

        "RLS estimation test completed."

    )

    plt.show()


if __name__ == "__main__":

    main()
