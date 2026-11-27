
import time

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    KP_BASE,
    KI_BASE
)

from casgs_rv.simulation.simulation import simulate
from casgs_rv.evaluation.metrics import evaluate
from casgs_rv.evaluation.cost_function import calculate_cost


def generate_baseline_reference(scenarios):

    baseline_reference = {}

    print("\nGenerating baseline references...")

    for scenario in scenarios:

        result = simulate(

            kp=KP_BASE,

            ki=KI_BASE,

            scenario=scenario

        )

        metrics = evaluate(result)

        baseline_reference[
            scenario.name
        ] = metrics

        print(
            f"Baseline evaluated: "
            f"{scenario.name}"
        )

    return baseline_reference


def evaluate_gain_pair(
    gain_id,
    kp,
    ki,
    scenarios,
    baseline_reference,
    source="LHS"
):

    scenario_records = []

    # Evaluate gain pair across all scenarios
    for scenario in scenarios:

        result = simulate(

            kp=kp,

            ki=ki,

            scenario=scenario

        )

        metrics = evaluate(result)

        # Get scenario-specific baseline
        baseline = baseline_reference[
            scenario.name
        ]

        # Calculate normalized performance cost
        cost = calculate_cost(

            metrics,

            baseline,

            duration=scenario.duration

        )

        # Store operating conditions and metrics
        record = {

            "gain_id": gain_id,

            "source": source,

            "kp": kp,

            "ki": ki,

            "scenario": scenario.name,

            "initial_load_w":
                scenario.initial_load,

            "final_load_w":
                scenario.final_load,

            "load_step_time_s":
                scenario.load_step_time,

            "load_ramp_time_s":
                scenario.load_ramp_time,

            "grid_sag_pu":
                scenario.grid_sag_pu,

            "grid_sag_start_s":
                scenario.grid_sag_start,

            "grid_sag_duration_s":
                scenario.grid_sag_duration,

            "noise_std_v":
                scenario.noise_std,

            "sensor_delay_s":
                scenario.sensor_delay,

            "capacitance_f":
                scenario.capacitance,

            "seed":
                scenario.seed,

            "duration_s":
                scenario.duration,

            "iae":
                metrics["iae"],

            "settling_time_ms":
                metrics["settling_time_ms"],

            "overshoot_v":
                metrics["overshoot_v"],

            "undershoot_v":
                metrics["undershoot_v"],

            "max_deviation_v":
                metrics["max_deviation_v"],

            "peak_current_a":
                metrics["peak_current_a"],

            "constraint_violations":
                metrics["constraint_violations"],

            "tripped":
                metrics["tripped"],

            "safe":
                metrics["safe"],

            "cost":
                cost

        }

        scenario_records.append(record)

    # Convert scenario records to DataFrame
    df = pd.DataFrame(
        scenario_records
    )

    # A gain pair is admissible only if
    # every disturbance scenario passes
    globally_safe = bool(
        df["safe"].all()
    )

    # Aggregate performance across scenarios
    summary = {

        "gain_id": gain_id,

        "source": source,

        "kp": kp,

        "ki": ki,

        "mean_cost":
            float(df["cost"].mean()),

        "worst_cost":
            float(df["cost"].max()),

        "mean_iae":
            float(df["iae"].mean()),

        "worst_voltage_deviation_v":
            float(
                df["max_deviation_v"].max()
            ),

        "peak_current_a":
            float(
                df["peak_current_a"].max()
            ),

        "total_violations":
            int(
                df["constraint_violations"].sum()
            ),

        "total_trips":
            int(df["tripped"].sum()),

        "passed_scenarios":
            int(df["safe"].sum()),

        "total_scenarios":
            len(df),

        "globally_safe":
            globally_safe

    }

    return summary, scenario_records


def construct_safe_region(
    gain_samples,
    scenarios
):

    start_time = time.perf_counter()

    baseline_reference = (
        generate_baseline_reference(
            scenarios
        )
    )

    gain_summaries = []
    training_records = []

    total_gains = len(gain_samples)

    print("\nEvaluating gain combinations...")
    print("=" * 65)

    for index, row in enumerate(
        gain_samples.itertuples(index=False),
        start=1
    ):

        summary, records = evaluate_gain_pair(

            gain_id=row.gain_id,

            kp=row.kp,

            ki=row.ki,

            scenarios=scenarios,

            baseline_reference=baseline_reference,

            source=row.source

        )

        gain_summaries.append(summary)

        training_records.extend(records)

        status = (

            "ADMISSIBLE"

            if summary["globally_safe"]

            else "REJECTED"

        )

        print(

            f"[{index}/{total_gains}] "

            f"Kp={row.kp:.4f} | "

            f"Ki={row.ki:.2f} | "

            f"Passed="

            f"{summary['passed_scenarios']}/"

            f"{summary['total_scenarios']} | "

            f"{status}"

        )

    # Create complete datasets
    summary_df = pd.DataFrame(
        gain_summaries
    )

    training_df = pd.DataFrame(
        training_records
    )

    # Extract empirically admissible gains
    safe_df = summary_df[

        summary_df["globally_safe"]

    ].copy()

    # Extract rejected gains
    unsafe_df = summary_df[

        ~summary_df["globally_safe"]

    ].copy()

    # Rank admissible gains by mean cost
    safe_df = safe_df.sort_values(
        ["mean_cost", "worst_cost"]
    ).reset_index(drop=True)

    elapsed_time = (
        time.perf_counter()
        - start_time
    )

    return {

        "summary": summary_df,

        "training_data": training_df,

        "safe_gains": safe_df,

        "unsafe_gains": unsafe_df,

        "baseline_reference":
            baseline_reference,

        "elapsed_time":
            elapsed_time

    }
