
from pathlib import Path
from dataclasses import replace

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    STARTUP_KP,
    STARTUP_KI,
    REFINED_SAFE_GAIN_PATH,
    REFINED_CONNECTED_GAIN_PATH,
    KP_RATE_LIMIT,
    KI_RATE_LIMIT,
    GAIN_UPDATE_INTERVAL_S,
    BUMPLESS_TOL_A,
    GAIN_MATCH_TOL,
    V_REF,
    V_MIN,
    V_MAX
)

from casgs_rv.plant.disturbances import get_scenarios

from casgs_rv.verification.gate3 import Gate3Result

from casgs_rv.simulation.adaptive_simulation import simulate_adaptive

from casgs_rv.control.controller import PIController

from casgs_rv.deployment.gain_deployment import GainDeploymentManager

from casgs_rv.evaluation.metrics import evaluate


OUTPUT_DIR = Path(
    "results/refined/deployment"
)


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("REFINED GAIN DEPLOYMENT TEST")
    print("=" * 65)

    connected = pd.read_csv(
        REFINED_CONNECTED_GAIN_PATH
    )

    controller = PIController(
        kp=STARTUP_KP,
        ki=STARTUP_KI
    )

    manager = GainDeploymentManager(
        controller=controller,
        safe_gain_path=REFINED_SAFE_GAIN_PATH
    )

    startup_index = manager.find_verified_index(
        STARTUP_KP,
        STARTUP_KI
    )

    if startup_index is None:

        raise RuntimeError(
            "Startup gains are not verified."
        )

    targets = connected.loc[
        connected["transition_steps"] > 0
    ].copy()

    print("\nVerified startup gains:")

    print("Kp:", STARTUP_KP)
    print("Ki:", STARTUP_KI)

    print(
        "Distinct reachable targets:",
        len(targets)
    )

    if targets.empty:

        print("HOLD: No reachable target.")
        return

    # Use nominal load step for the initial
    # dynamic deployment functional test.

    scenario = get_scenarios()[0]

    scenario = replace(
        scenario,
        duration=0.80,
        load_step_time=0.50
    )

    summaries = []
    all_logs = []

    example_result = None
    example_steps = -1

    for index, target in enumerate(
        targets.itertuples(index=False),
        start=1
    ):

        kp = float(target.kp)
        ki = float(target.ki)

        print(
            f"\n[{index}/{len(targets)}] "
            f"Testing Kp={kp:.6f}, "
            f"Ki={ki:.6f}"
        )

        # TEST FIXTURE ONLY:
        # This does not represent actual
        # replay verification approval.

        test_approval = Gate3Result(
            decision="APPROVE",
            passed=True,
            kp=kp,
            ki=ki,
            reason=(
                "Synthetic approval for "
                "deployment functional testing only."
            )
        )

        result = simulate_adaptive(
            scenario=scenario,
            gate3_result=test_approval,
            deployment_time=0.10,
            initial_kp=STARTUP_KP,
            initial_ki=STARTUP_KI,
            safe_gain_path=REFINED_SAFE_GAIN_PATH
        )

        logs = pd.DataFrame(
            result["deployment_history"]
        )

        if not logs.empty:

            logs["test_id"] = index

            logs["approval_source"] = (
                "SYNTHETIC_TEST_ONLY"
            )

            all_logs.append(logs)

            applied = logs.loc[
                logs["decision"].isin(
                    ["DEPLOYING", "COMPLETE"]
                )
            ]

        else:

            applied = pd.DataFrame()

        final_kp = float(
            result["kp_history"][-1]
        )

        final_ki = float(
            result["ki_history"][-1]
        )

        target_reached = bool(
            np.allclose(
                [final_kp, final_ki],
                [kp, ki],
                atol=GAIN_MATCH_TOL,
                rtol=0.0
            )
        )

        kp_changes = np.abs(
            np.diff(result["kp_history"])
        )

        ki_changes = np.abs(
            np.diff(result["ki_history"])
        )

        max_kp_step = (
            float(kp_changes.max())
            if len(kp_changes) else 0.0
        )

        max_ki_step = (
            float(ki_changes.max())
            if len(ki_changes) else 0.0
        )

        rate_limit_passed = bool(
            max_kp_step <= (
                KP_RATE_LIMIT
                * GAIN_UPDATE_INTERVAL_S
                + GAIN_MATCH_TOL
            )
            and
            max_ki_step <= (
                KI_RATE_LIMIT
                * GAIN_UPDATE_INTERVAL_S
                + GAIN_MATCH_TOL
            )
        )

        active_pairs = np.unique(
            np.column_stack([
                result["kp_history"],
                result["ki_history"]
            ]),
            axis=0
        )

        membership_passed = all(
            manager.find_verified_index(
                float(pair[0]),
                float(pair[1])
            ) is not None
            for pair in active_pairs
        )

        if applied.empty:

            max_output_jump = np.nan
            bumpless_passed = False

        else:

            max_output_jump = float(
                applied["output_jump_a"]
                .abs()
                .max()
            )

            bumpless_passed = bool(
                max_output_jump
                <= BUMPLESS_TOL_A
            )

        metrics = evaluate(result)

        passed = bool(
            target_reached
            and rate_limit_passed
            and membership_passed
            and bumpless_passed
            and not result["tripped"]
            and metrics["safe"]
        )

        summary = {
            "test_id": index,
            "approval_source":
                "SYNTHETIC_TEST_ONLY",
            "target_kp": kp,
            "target_ki": ki,
            "final_kp": final_kp,
            "final_ki": final_ki,
            "expected_transition_steps":
                int(target.transition_steps),
            "applied_updates": len(applied),
            "target_reached": target_reached,
            "max_kp_step": max_kp_step,
            "max_ki_step": max_ki_step,
            "rate_limit_passed":
                rate_limit_passed,
            "membership_passed":
                membership_passed,
            "max_output_jump_a":
                max_output_jump,
            "bumpless_passed":
                bumpless_passed,
            "tripped": result["tripped"],
            "constraint_violations":
                metrics["constraint_violations"],
            "safe": metrics["safe"],
            "test_passed": passed
        }

        summaries.append(summary)

        if (
            passed
            and target.transition_steps
            > example_steps
        ):

            example_result = result

            example_steps = (
                target.transition_steps
            )

        print(
            "Target reached:",
            target_reached
        )

        print(
            "Applied gain updates:",
            len(applied)
        )

        print(
            "Rate limits:",
            rate_limit_passed
        )

        print(
            "Verified membership:",
            membership_passed
        )

        print(
            "Bumpless transfer:",
            bumpless_passed
        )

        print(
            "Constraint violations:",
            metrics["constraint_violations"]
        )

        print(
            "RESULT:",
            "PASS" if passed else "FAIL"
        )

    # Save test results

    summary_df = pd.DataFrame(
        summaries
    )

    summary_df.to_csv(
        OUTPUT_DIR
        / "refined_deployment_summary.csv",
        index=False
    )

    if all_logs:

        pd.concat(
            all_logs,
            ignore_index=True
        ).to_csv(
            OUTPUT_DIR
            / "refined_deployment_log.csv",
            index=False
        )

    # Plot a successful transition

    if example_result is not None:

        result = example_result

        fig, axes = plt.subplots(
            4, 1,
            figsize=(13, 11),
            sharex=True
        )

        t = result["time"]

        axes[0].plot(
            t,
            result["voltage"],
            label="DC-link voltage"
        )

        axes[0].axhline(
            V_REF,
            linestyle="--",
            label="Reference"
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

        axes[1].step(
            t,
            result["kp_history"],
            where="post"
        )

        axes[1].set_ylabel("Kp")

        axes[2].step(
            t,
            result["ki_history"],
            where="post"
        )

        axes[2].set_ylabel("Ki")

        axes[3].plot(
            t,
            result["current_ref"]
        )

        axes[3].set_ylabel(
            "Current reference (A)"
        )

        axes[3].set_xlabel("Time (s)")

        for ax in axes:

            ax.axvline(
                0.10,
                color="orange",
                linestyle="--",
                alpha=0.7
            )

            ax.axvline(
                0.50,
                color="gray",
                linestyle="--",
                alpha=0.7
            )

            ax.grid(True, alpha=0.3)

        fig.suptitle(
            "Verified Gain Transition "
            "- Functional Test Only"
        )

        fig.tight_layout()

        fig.savefig(
            OUTPUT_DIR
            / "refined_gain_transition.png",
            dpi=180
        )

        plt.close(fig)

    passed_count = int(
        summary_df["test_passed"].sum()
    )

    print("\n" + "=" * 65)

    print("REFINED DEPLOYMENT TEST REPORT")

    print("=" * 65)

    print("Total tests:", len(summary_df))

    print("Passed:", passed_count)

    print(
        "Failed:",
        len(summary_df) - passed_count
    )

    print(
        "Targets reached:",
        int(
            summary_df[
                "target_reached"
            ].sum()
        )
    )

    print(
        "\nRefined gain deployment "
        "testing completed."
    )

    print(
        "NOTE: Synthetic approvals were used. "
        "Actual AI approval is not yet validated."
    )


if __name__ == "__main__":

    main()
