
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    KP_RATE_LIMIT,
    KI_RATE_LIMIT,
    GAIN_UPDATE_INTERVAL_S
)

from casgs_rv.plant.disturbances import get_scenarios

from casgs_rv.verification.safe_region import (
    generate_baseline_reference,
    evaluate_gain_pair
)

from casgs_rv.control.controller import PIController
from casgs_rv.deployment.gain_deployment import GainDeploymentManager


# ==========================================
# Local refinement configuration
# ==========================================

GRID_RADIUS = 4

KP_RESOLUTION = 0.04
KI_RESOLUTION = 15.0

OUTPUT_DIR = Path("results/refined")


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("CASGS-RV SAFE GAIN REGION REFINEMENT")
    print("=" * 65)

    # Load original experiment results

    summary = pd.read_csv(
        "results/gain_evaluation.csv"
    )

    training_data = pd.read_csv(
        "results/training_dataset.csv"
    )

    gain_samples = pd.read_csv(
        "results/gain_samples.csv"
    )

    original_safe = summary.loc[

        summary["globally_safe"]
        .astype(str)
        .str.lower()
        .eq("true")

    ].copy()

    if original_safe.empty:

        print("HOLD: No verified anchor available.")
        return

    # Select the best existing verified gain

    anchor = original_safe.sort_values(
        "mean_cost"
    ).iloc[0]

    anchor_kp = float(anchor["kp"])
    anchor_ki = float(anchor["ki"])

    print("\nVerified anchor:")

    print(f"Kp = {anchor_kp:.8f}")
    print(f"Ki = {anchor_ki:.8f}")

    print(
        "Original verified gains:",
        len(original_safe)
    )

    # Ensure sampling resolution respects
    # existing deployment rate limits

    kp_step = min(

        KP_RESOLUTION,

        0.8 * KP_RATE_LIMIT
        * GAIN_UPDATE_INTERVAL_S

    )

    ki_step = min(

        KI_RESOLUTION,

        0.8 * KI_RATE_LIMIT
        * GAIN_UPDATE_INTERVAL_S

    )

    # ======================================
    # Generate local gain combinations
    # ======================================

    candidates = []

    existing = gain_samples[
        ["kp", "ki"]
    ].to_numpy(dtype=float)

    next_id = int(
        gain_samples["gain_id"].max()
    ) + 1

    for i in range(
        -GRID_RADIUS,
        GRID_RADIUS + 1
    ):

        for j in range(
            -GRID_RADIUS,
            GRID_RADIUS + 1
        ):

            kp = anchor_kp + i * kp_step
            ki = anchor_ki + j * ki_step

            if not (

                KP_MIN <= kp <= KP_MAX

                and KI_MIN <= ki <= KI_MAX

            ):

                continue

            duplicate = np.any(

                np.all(

                    np.isclose(

                        existing,

                        [kp, ki],

                        atol=1e-8,

                        rtol=0.0

                    ),

                    axis=1

                )

            )

            if duplicate:

                continue

            candidates.append({

                "gain_id": next_id,

                "kp": float(kp),

                "ki": float(ki),

                "source": "Local Refinement"

            })

            next_id += 1

    print(
        "\nNew candidate gains:",
        len(candidates)
    )

    scenarios = get_scenarios()

    baseline_reference = (
        generate_baseline_reference(
            scenarios
        )
    )

    new_summaries = []
    new_training_records = []

    # ======================================
    # Verify every new candidate
    # ======================================

    for index, candidate in enumerate(
        candidates,
        start=1
    ):

        result, records = evaluate_gain_pair(

            gain_id=candidate["gain_id"],

            kp=candidate["kp"],

            ki=candidate["ki"],

            scenarios=scenarios,

            baseline_reference=(
                baseline_reference
            ),

            source=candidate["source"]

        )

        new_summaries.append(result)

        new_training_records.extend(
            records
        )

        status = (

            "VERIFIED"

            if result["globally_safe"]

            else "REJECTED"

        )

        print(

            f"[{index}/{len(candidates)}] "

            f"Kp={candidate['kp']:.5f} | "

            f"Ki={candidate['ki']:.3f} | "

            f"Passed="
            f"{result['passed_scenarios']}/"
            f"{result['total_scenarios']} | "

            f"{status}",

            flush=True

        )

    # ======================================
    # Merge original and refined datasets
    # ======================================

    refined_summary = pd.concat(

        [

            summary,

            pd.DataFrame(new_summaries)

        ],

        ignore_index=True

    )

    refined_training = pd.concat(

        [

            training_data,

            pd.DataFrame(
                new_training_records
            )

        ],

        ignore_index=True

    )

    refined_samples = pd.concat(

        [

            gain_samples,

            pd.DataFrame(candidates)

        ],

        ignore_index=True

    )

    safe_mask = (

        refined_summary["globally_safe"]
        .astype(str)
        .str.lower()
        .eq("true")

    )

    safe_gains = refined_summary.loc[
        safe_mask
    ].copy()

    unsafe_gains = refined_summary.loc[
        ~safe_mask
    ].copy()

    safe_gains = safe_gains.sort_values(
        "mean_cost"
    )

    # ======================================
    # Save refined datasets separately
    # ======================================

    refined_summary.to_csv(

        OUTPUT_DIR / "gain_evaluation.csv",

        index=False

    )

    refined_training.to_csv(

        OUTPUT_DIR / "training_dataset.csv",

        index=False

    )

    refined_samples.to_csv(

        OUTPUT_DIR / "gain_samples.csv",

        index=False

    )

    safe_gains.to_csv(

        OUTPUT_DIR / "safe_gains.csv",

        index=False

    )

    unsafe_gains.to_csv(

        OUTPUT_DIR / "unsafe_gains.csv",

        index=False

    )

    # ======================================
    # Check deployment connectivity
    # ======================================

    controller = PIController(

        kp=anchor_kp,

        ki=anchor_ki

    )

    manager = GainDeploymentManager(

        controller=controller,

        safe_gain_path=str(

            OUTPUT_DIR / "safe_gains.csv"

        )

    )

    start_index = manager.find_verified_index(

        anchor_kp,

        anchor_ki

    )

    if start_index is None:

        raise RuntimeError(

            "Verified startup gain unavailable."

        )

    connected = []

    for target_index, gains in enumerate(
        manager.safe_gains
    ):

        path = manager.find_transition_path(

            start_index,

            target_index

        )

        if path is not None:

            connected.append({

                "kp": float(gains[0]),

                "ki": float(gains[1]),

                "transition_steps": len(path)

            })

    connected_df = pd.DataFrame(
        connected
    )

    connected_df.to_csv(

        OUTPUT_DIR / "connected_gains.csv",

        index=False

    )

    # ======================================
    # Save startup and fallback configuration
    # ======================================

    report = {

        "startup_kp": anchor_kp,

        "startup_ki": anchor_ki,

        "fallback_kp": anchor_kp,

        "fallback_ki": anchor_ki,

        "original_candidates": len(summary),

        "new_candidates": len(candidates),

        "total_candidates": len(
            refined_summary
        ),

        "original_safe_gains": len(
            original_safe
        ),

        "refined_safe_gains": len(
            safe_gains
        ),

        "connected_safe_gains": len(
            connected_df
        ),

        "training_records": len(
            refined_training
        ),

        "distinct_reachable_target_available": (

            len(connected_df) > 1

        )

    }

    with open(

        OUTPUT_DIR / "refinement_report.json",

        "w"

    ) as file:

        json.dump(

            report,

            file,

            indent=4

        )

    # ======================================
    # Plot refined safe gain region
    # ======================================

    fig, axes = plt.subplots(

        1, 2,

        figsize=(15, 6)

    )

    axes[0].scatter(

        unsafe_gains["kp"],

        unsafe_gains["ki"],

        color="red",

        alpha=0.35,

        label="Rejected gains"

    )

    axes[0].scatter(

        safe_gains["kp"],

        safe_gains["ki"],

        color="green",

        label="Verified gains"

    )

    axes[0].set_title(

        "Complete Empirical Gain Region"

    )

    local = refined_summary.loc[

        refined_summary["source"].eq(
            "Local Refinement"
        )

    ]

    axes[1].scatter(

        local["kp"],

        local["ki"],

        color="gray",

        alpha=0.4,

        label="Local candidates"

    )

    axes[1].scatter(

        safe_gains["kp"],

        safe_gains["ki"],

        color="green",

        label="Verified gains"

    )

    axes[1].scatter(

        connected_df["kp"],

        connected_df["ki"],

        facecolors="none",

        edgecolors="blue",

        s=100,

        label="Reachable verified gains"

    )

    axes[1].scatter(

        anchor_kp,

        anchor_ki,

        marker="*",

        color="orange",

        s=250,

        label="Verified startup"

    )

    axes[1].set_xlim(

        anchor_kp - (GRID_RADIUS + 1) * kp_step,

        anchor_kp + (GRID_RADIUS + 1) * kp_step

    )

    axes[1].set_ylim(

        anchor_ki - (GRID_RADIUS + 1) * ki_step,

        anchor_ki + (GRID_RADIUS + 1) * ki_step

    )

    axes[1].set_title(

        "Local Safe Region and Connectivity"

    )

    for ax in axes:

        ax.set_xlabel("Kp")

        ax.set_ylabel("Ki")

        ax.grid(True, alpha=0.3)

        ax.legend()

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR / "refined_safe_region.png",

        dpi=180

    )

    # ======================================
    # Final report
    # ======================================

    print("\n" + "=" * 65)

    print("SAFE REGION REFINEMENT REPORT")

    print("=" * 65)

    for key, value in report.items():

        print(f"{key}: {value}")

    if len(connected_df) <= 1:

        print(

            "\nHOLD: No distinct reachable "
            "verified gain is available."

        )

    else:

        print(

            "\nMultiple reachable verified "
            "gain combinations available."

        )

    print(

        "\nSafe gain region refinement completed."

    )

    plt.show()


if __name__ == "__main__":

    main()
