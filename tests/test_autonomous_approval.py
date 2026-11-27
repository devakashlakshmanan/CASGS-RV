
from pathlib import Path

import pandas as pd

import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    AI_APPROVAL_OUTPUT_DIR
)

from casgs_rv.plant.disturbances import get_scenarios

from casgs_rv.pipeline.autonomous_approval import (
    AutonomousApprovalPipeline
)


OUTPUT_DIR = Path(
    AI_APPROVAL_OUTPUT_DIR
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def main():

    print("=" * 65)

    print(
        "CASGS-RV AUTONOMOUS "
        "THREE-GATE APPROVAL"
    )

    print("=" * 65)

    pipeline = AutonomousApprovalPipeline()

    summaries = []

    candidate_records = []

    replay_records = []

    scenarios = get_scenarios()

    for index, scenario in enumerate(
        scenarios,
        start=1
    ):

        print(

            f"\n[{index}/{len(scenarios)}] "

            f"{scenario.name}"

        )

        result = pipeline.evaluate(
            scenario
        )

        summaries.append(result)

        candidate_records.extend(
            pipeline.candidate_records
        )

        replay_records.extend(
            pipeline.replay_records
        )

        print(

            "RLS convergence:",

            result["rls_converged"]

        )

        print(

            "Independent validation:",

            result["independent_passed"]

        )

        print(

            "Estimate fresh:",

            result["fresh"]

        )

        print(

            "Candidates evaluated:",

            result["candidates_evaluated"]

        )

        print(

            "Decision:",

            result["decision"]

        )

        print(

            "Stage:",

            result["stage"]

        )

        print(

            "Reason:",

            result["reason"]

        )

        if result["decision"] == "APPROVE":

            print(

                "Approved Kp:",

                result["approved_kp"]

            )

            print(

                "Approved Ki:",

                result["approved_ki"]

            )

            print(

                "Mean replay improvement:",

                result["mean_improvement_pct"]

            )

        print(

            "Execution time:",

            round(
                result["execution_time_s"],
                3
            ),

            "seconds"

        )

        # Save incremental results.

        pd.DataFrame(summaries).to_csv(

            OUTPUT_DIR
            / "autonomous_summary.csv",

            index=False

        )

        pd.DataFrame(
            candidate_records
        ).to_csv(

            OUTPUT_DIR
            / "candidate_audit.csv",

            index=False

        )

        pd.DataFrame(
            replay_records
        ).to_csv(

            OUTPUT_DIR
            / "replay_cases.csv",

            index=False

        )

    summary = pd.DataFrame(summaries)

    candidates = pd.DataFrame(
        candidate_records
    )

    approvals = summary.loc[

        summary["decision"] == "APPROVE"

    ].copy()

    approvals.to_csv(

        OUTPUT_DIR
        / "approved_gains.csv",

        index=False

    )

    stage_counts = summary[
        "stage"
    ].value_counts()

    stage_counts.rename_axis(
        "stage"
    ).reset_index(
        name="count"
    ).to_csv(

        OUTPUT_DIR
        / "decision_stage_counts.csv",

        index=False

    )

    # ======================================
    # Plot approval decisions
    # ======================================

    fig, ax = plt.subplots(
        figsize=(8, 5)
    )

    decisions = summary[
        "decision"
    ].value_counts().reindex(

        ["APPROVE", "HOLD"],

        fill_value=0

    )

    ax.bar(

        decisions.index,

        decisions.values,

        color=["seagreen", "darkorange"]

    )

    ax.set_ylabel("Number of scenarios")

    ax.set_title(
        "CASGS-RV Genuine AI Decisions"
    )

    ax.set_ylim(
        0,
        len(summary) + 1
    )

    ax.grid(
        axis="y",
        alpha=0.3
    )

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR
        / "approval_decisions.png",

        dpi=150

    )

    plt.close(fig)

    # ======================================
    # Plot decision stages
    # ======================================

    fig, ax = plt.subplots(
        figsize=(10, 5)
    )

    stage_counts.plot.bar(ax=ax)

    ax.set_ylabel(
        "Number of scenarios"
    )

    ax.set_title(
        "Approval and HOLD Decision Stages"
    )

    ax.tick_params(
        axis="x",
        rotation=30
    )

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR
        / "decision_stages.png",

        dpi=150

    )

    plt.close(fig)

    # ======================================
    # Final report
    # ======================================

    print("\n" + "=" * 65)

    print("AUTONOMOUS APPROVAL REPORT")

    print("=" * 65)

    print(

        "Total scenarios:",

        len(summary)

    )

    print(

        "RLS convergence:",

        summary["rls_converged"].sum()

    )

    print(

        "Independent validation:",

        summary["independent_passed"].sum()

    )

    print(

        "Fresh estimates:",

        summary["fresh"].sum()

    )

    print(

        "Candidates evaluated:",

        len(candidates)

    )

    print(

        "Genuine approvals:",

        len(approvals)

    )

    print(

        "HOLD decisions:",

        len(summary) - len(approvals)

    )

    print(

        "Replay cases executed:",

        len(replay_records)

    )

    print("\nDecision stages:")

    print(stage_counts.to_string())

    if approvals.empty:

        print(

            "\nNo candidate approved. "

            "Inspect the decision audit "

            "before attempting deployment."

        )

    else:

        print("\nGenuine approved gains:")

        print(

            approvals[[

                "scenario",

                "approved_kp",

                "approved_ki",

                "overall_certainty",

                "mean_improvement_pct"

            ]].to_string(index=False)

        )

    print(

        "\nAutonomous three-gate "

        "approval testing completed."

    )


if __name__ == "__main__":

    main()
