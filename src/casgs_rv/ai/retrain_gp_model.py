
import json
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.ai.gp_model import GPCostModel
from casgs_rv.plant.disturbances import get_scenarios
from casgs_rv.ai.candidate_selection import recommend_candidates


# Refined dataset paths

DATASET_PATH = Path(
    "results/refined/training_dataset.csv"
)

SAFE_GAIN_PATH = Path(
    "results/refined/safe_gains.csv"
)

MODEL_PATH = Path(
    "models/gp_refined_model.joblib"
)

OUTPUT_DIR = Path("results/refined")


def main():

    print("=" * 65)
    print("CASGS-RV REFINED GP MODEL TRAINING")
    print("=" * 65)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    MODEL_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if not DATASET_PATH.exists():

        raise FileNotFoundError(DATASET_PATH)

    if not SAFE_GAIN_PATH.exists():

        raise FileNotFoundError(SAFE_GAIN_PATH)

    dataset = pd.read_csv(DATASET_PATH)

    safe_gains = pd.read_csv(SAFE_GAIN_PATH)

    print("\nTraining records:", len(dataset))

    print(
        "Available verified gains:",
        len(safe_gains)
    )

    # Train refined Gaussian Process model

    model = GPCostModel()

    print("\nTraining Gaussian Process model...")

    metrics = model.train(
        str(DATASET_PATH)
    )

    model.save(str(MODEL_PATH))

    print("\nRefined GP model saved.")

    # Save training metrics separately
    # Exclude prediction tables from JSON

    report = {}

    for key, value in metrics.items():

        if isinstance(
            value,
            (str, int, float, bool)
        ):

            report[key] = value

        elif hasattr(value, "item"):

            try:

                report[key] = value.item()

            except (ValueError, TypeError):

                pass

    with open(

        OUTPUT_DIR / "gp_refined_metrics.json",

        "w"

    ) as file:

        json.dump(

            report,

            file,

            indent=4

        )

    print("\nGP MODEL PERFORMANCE")

    for key, value in report.items():

        print(f"{key}: {value}")

    # Generate refined AI recommendations

    all_candidates = []

    print("\nGENERATING AI RECOMMENDATIONS")

    for scenario in get_scenarios():

        print("\nScenario:", scenario.name)

        candidates = recommend_candidates(

            gp_model=model,

            scenario=scenario,

            safe_gain_path=str(
                SAFE_GAIN_PATH
            ),

            top_n=5

        )

        if candidates.empty:

            print("HOLD: No admissible candidate.")

            continue

        candidates = candidates.copy()

        candidates["scenario"] = scenario.name

        all_candidates.append(candidates)

        best = candidates.iloc[0]

        print(f"Kp: {best['kp']:.8f}")

        print(f"Ki: {best['ki']:.8f}")

        print(
            "Predicted cost:",
            best["predicted_cost"]
        )

        print(
            "GP uncertainty:",
            best["uncertainty_log"]
        )

        print("Status: PROPOSED ONLY")

    if all_candidates:

        recommendations = pd.concat(

            all_candidates,

            ignore_index=True

        )

    else:

        recommendations = pd.DataFrame(

            columns=[

                "scenario",

                "kp",

                "ki",

                "predicted_cost",

                "uncertainty_log"

            ]

        )

    recommendations.to_csv(

        OUTPUT_DIR
        / "gp_refined_candidates.csv",

        index=False

    )

    # Plot preferred gains

    if not recommendations.empty:

        best_candidates = (

            recommendations

            .groupby(
                "scenario",
                sort=False
            )

            .head(1)

        )

        fig, axes = plt.subplots(

            1, 2,

            figsize=(15, 7)

        )

        axes[0].barh(

            best_candidates["scenario"],

            best_candidates["kp"]

        )

        axes[0].set_title(
            "AI Recommended Kp"
        )

        axes[0].set_xlabel("Kp")

        axes[1].barh(

            best_candidates["scenario"],

            best_candidates["ki"]

        )

        axes[1].set_title(
            "AI Recommended Ki"
        )

        axes[1].set_xlabel("Ki")

        for ax in axes:

            ax.grid(
                True,
                alpha=0.3
            )

        fig.tight_layout()

        fig.savefig(

            OUTPUT_DIR
            / "gp_refined_recommendations.png",

            dpi=180

        )

        plt.close(fig)

    print("\n" + "=" * 65)

    print("REFINED GP TRAINING COMPLETED")

    print("=" * 65)

    print("Model:", MODEL_PATH)

    print(
        "Recommendations:",
        len(recommendations)
    )

    print(
        "All recommendations require "
        "three-gate verification."
    )


if __name__ == "__main__":

    main()
