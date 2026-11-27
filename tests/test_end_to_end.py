
from pathlib import Path

import numpy as np

import pandas as pd

import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    E2E_TEST_SEEDS,
    E2E_OUTPUT_DIR,
    E2E_DISTURBANCE_TIME_S
)

from casgs_rv.plant.disturbances import (
    get_scenarios
)

from casgs_rv.pipeline.autonomous_approval import (
    AutonomousApprovalPipeline
)

from casgs_rv.pipeline.end_to_end import (
    evaluate_pair
)


OUTPUT_DIR = Path(
    E2E_OUTPUT_DIR
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def save_waveform(
    scenario,
    baseline,
    adaptive
):

    filename = "".join(

        character.lower()

        if character.isalnum()

        else "_"

        for character in scenario.name

    )

    fig, axes = plt.subplots(

        3, 1,

        figsize=(11, 10),

        sharex=True

    )

    axes[0].plot(

        baseline["time"],

        baseline["voltage"],

        label="Verified Startup PI",

        color="gray",

        linestyle="--"

    )

    axes[0].plot(

        adaptive["time"],

        adaptive["voltage"],

        label="CASGS-RV",

        color="teal"

    )

    axes[0].axhline(

        V_REF,

        color="black",

        linestyle=":"

    )

    for limit in [V_MIN, V_MAX]:

        axes[0].axhline(

            limit,

            color="red",

            linestyle=":",

            alpha=0.6

        )

    axes[0].set_ylabel(
        "DC-link voltage (V)"
    )

    axes[0].legend()

    axes[1].plot(

        adaptive["time"],

        adaptive["kp_history"],

        color="navy"

    )

    axes[1].set_ylabel("Kp")

    axes[2].plot(

        adaptive["time"],

        adaptive["ki_history"],

        color="teal"

    )

    axes[2].set_ylabel("Ki")

    axes[2].set_xlabel("Time (s)")

    for ax in axes:

        ax.axvline(

            E2E_DISTURBANCE_TIME_S,

            color="orange",

            linestyle="--",

            alpha=0.7

        )

        ax.grid(alpha=0.3)

    fig.suptitle(

        f"CASGS-RV End-to-End: "

        f"{scenario.name}"

    )

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR
        / f"{filename}_response.png",

        dpi=150

    )

    plt.close(fig)


def main():

    print("=" * 65)

    print("CASGS-RV END-TO-END VALIDATION")

    print("=" * 65)

    print(
        "Mode: OFFLINE SIMULATION"
    )

    pipeline = AutonomousApprovalPipeline()

    records = []

    approval_records = []

    deployment_records = []

    runtime_records = []

    scenarios = get_scenarios()

    for index, scenario in enumerate(

        scenarios,

        start=1

    ):

        print(

            f"\n[{index}/{len(scenarios)}] "

            f"{scenario.name}"

        )

        # Generate a fresh genuine approval.
        # No historical or synthetic approvals.

        approval = pipeline.evaluate(
            scenario
        )

        approved_result = (
            pipeline.approved_result
        )

        approval_records.append(
            approval
        )

        print(

            "AI decision:",

            approval["decision"]

        )

        print(

            "Reason:",

            approval["reason"]

        )

        for seed in E2E_TEST_SEEDS:

            record, baseline, adaptive = (

                evaluate_pair(

                    scenario,

                    approval,

                    approved_result,

                    seed

                )

            )

            records.append(record)

            for method, result in [

                ("Startup PI", baseline),

                ("CASGS-RV", adaptive)

            ]:

                for item in result.get(

                    "deployment_history",

                    []

                ):

                    deployment_records.append({

                        "scenario":
                            scenario.name,

                        "seed": seed,

                        "method": method,

                        **item

                    })

                for item in result.get(

                    "runtime_history",

                    []

                ):

                    runtime_records.append({

                        "scenario":
                            scenario.name,

                        "seed": seed,

                        "method": method,

                        **item

                    })

            print(

                f"Seed {seed} | "

                f"Updates: "

                f"{record['gain_updates']} | "

                f"Target reached: "

                f"{record['target_reached']} | "

                f"Safe: "

                f"{record['adaptive_safe']} | "

                f"IAE improvement: "

                f"{record['improvement_iae_pct']:.2f}%"

            )

            if seed == E2E_TEST_SEEDS[0]:

                save_waveform(

                    scenario,

                    baseline,

                    adaptive

                )

            # Save results incrementally.

            pd.DataFrame(records).to_csv(

                OUTPUT_DIR
                / "e2e_results.csv",

                index=False

            )

            pd.DataFrame(
                approval_records
            ).to_csv(

                OUTPUT_DIR
                / "e2e_approvals.csv",

                index=False

            )

            pd.DataFrame(
                deployment_records
            ).to_csv(

                OUTPUT_DIR
                / "e2e_deployment_log.csv",

                index=False

            )

            pd.DataFrame(
                runtime_records
            ).to_csv(

                OUTPUT_DIR
                / "e2e_runtime_log.csv",

                index=False

            )

    df = pd.DataFrame(records)

    approved = df.loc[

        df["genuine_approval"]

    ].copy()

    deployed = approved.loc[

        approved[
            "target_reached_before_event"
        ]

    ].copy()

    hold = df.loc[

        ~df["genuine_approval"]

    ].copy()

    summary = {

        "total_paired_tests":
            len(df),

        "genuine_approval_scenarios":
            sum(

                item["decision"]
                == "APPROVE"

                for item in approval_records

            ),

        "approved_test_runs":
            len(approved),

        "successful_pre_event_deployments":
            len(deployed),

        "approved_deployment_tests_passed":
            int(

                approved[
                    "deployment_test_passed"
                ].sum()

            ),

        "hold_test_runs":
            len(hold),

        "hold_without_gain_changes":
            int(

                (
                    hold["gain_updates"] == 0
                ).sum()

            ),

        "baseline_safe_runs":
            int(df["baseline_safe"].sum()),

        "adaptive_safe_runs":
            int(df["adaptive_safe"].sum()),

        "baseline_trips":
            int(df["baseline_tripped"].sum()),

        "adaptive_trips":
            int(df["adaptive_tripped"].sum()),

        "baseline_violations":
            int(df["baseline_violations"].sum()),

        "adaptive_violations":
            int(df["adaptive_violations"].sum()),

        "total_gain_updates":
            int(df["gain_updates"].sum()),

        "maximum_output_jump_a":
            df["max_output_jump_a"].max(),

        "real_time_eligible_runs":
            int(df["real_time_eligible"].sum())

    }

    pd.DataFrame(
        [summary]
    ).to_csv(

        OUTPUT_DIR
        / "e2e_summary.csv",

        index=False

    )

    # Paired performance improvements.
    # Keep all-run and deployed-only
    # statistics separate.

    comparison = []

    for label, subset in [

        ("All scenarios", df),

        ("Successfully deployed", deployed),

        ("HOLD scenarios", hold)

    ]:

        for metric in [

            "iae",

            "settling_time_ms",

            "overshoot_v",

            "undershoot_v",

            "max_deviation_v",

            "peak_current_a"

        ]:

            values = subset[

                f"improvement_{metric}_pct"

            ].replace(

                [np.inf, -np.inf],

                np.nan

            ).dropna()

            comparison.append({

                "group": label,

                "metric": metric,

                "valid_pairs": len(values),

                "mean_improvement_pct": (

                    values.mean()

                    if len(values)

                    else np.nan

                ),

                "median_improvement_pct": (

                    values.median()

                    if len(values)

                    else np.nan

                )

            })

    pd.DataFrame(comparison).to_csv(

        OUTPUT_DIR
        / "e2e_paired_improvements.csv",

        index=False

    )

    print("\n" + "=" * 65)

    print("END-TO-END VALIDATION REPORT")

    print("=" * 65)

    for key, value in summary.items():

        print(f"{key}: {value}")

    print(

        "\nEnd-to-end validation completed."

    )


if __name__ == "__main__":

    main()
