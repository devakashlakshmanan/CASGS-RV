
from pathlib import Path

import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.ai.gp_model import GPCostModel

from casgs_rv.ai.candidate_selection import (
    recommend_candidates
)

from casgs_rv.plant.disturbances import get_scenarios

from casgs_rv.core.config import GP_MODEL_PATH


def main():

    output_dir = Path("results")

    output_dir.mkdir(
        exist_ok=True
    )

    dataset_path = (
        output_dir
        / "training_dataset.csv"
    )

    safe_gain_path = (
        output_dir
        / "safe_gains.csv"
    )

    if not dataset_path.exists():

        raise FileNotFoundError(
            "Complete Step 5 first."
        )

    print("=" * 65)

    print(
        "CASGS-RV - Gaussian Process AI Training"
    )

    print("=" * 65)

    # Create and train AI model
    gp = GPCostModel()

    results = gp.train(
        dataset_path
    )

    # Save model
    gp.save(
        GP_MODEL_PATH
    )

    # Extract prediction results
    predictions = results[
        "predictions"
    ]

    predictions.to_csv(

        output_dir
        / "gp_test_predictions.csv",

        index=False

    )

    # Save evaluation metrics
    summary = {

        key: value

        for key, value in results.items()

        if key != "predictions"

    }

    with open(

        output_dir
        / "gp_model_metrics.json",

        "w"

    ) as file:

        json.dump(

            summary,

            file,

            indent=4

        )

    # Display model performance
    print("\n" + "=" * 65)

    print("AI MODEL PERFORMANCE")

    print("=" * 65)

    print(

        f"MAE: "

        f"{results['mae']:.6f}"

    )

    print(

        f"RMSE: "

        f"{results['rmse']:.6f}"

    )

    print(

        f"R2 Score: "

        f"{results['r2']:.6f}"

    )

    print(

        "95% interval coverage: "

        f"{results['coverage_95'] * 100:.2f}%"

    )

    print(

        "Training time: "

        f"{results['training_time_s']:.2f} seconds"

    )

    print("\nOptimized kernel:")

    print(results["kernel"])

    # Scenario-wise model performance
    scenario_errors = (

        predictions.groupby("scenario")

        ["absolute_error"]

        .mean()

        .sort_values()

    )

    print("\nScenario-wise MAE:")

    print(scenario_errors)

    # ======================================
    # Graph 1: Actual vs predicted cost
    # ======================================

    actual = predictions[
        "actual_cost"
    ].to_numpy()

    predicted = predictions[
        "predicted_cost"
    ].to_numpy()

    actual_log = np.log1p(actual)

    predicted_log = np.log1p(predicted)

    fig1, ax1 = plt.subplots(
        figsize=(8, 7)
    )

    ax1.scatter(

        actual_log,

        predicted_log,

        alpha=0.65,

        color="royalblue"

    )

    maximum = max(

        actual_log.max(),

        predicted_log.max(),

        1e-6

    )

    ax1.plot(

        [0, maximum],

        [0, maximum],

        "r--",

        label="Ideal prediction"

    )

    ax1.set_xlabel(
        "Actual log(1 + cost)"
    )

    ax1.set_ylabel(
        "Predicted log(1 + cost)"
    )

    ax1.set_title(
        "GP - Actual vs Predicted Cost"
    )

    ax1.legend()
    ax1.grid(True, alpha=0.3)

    fig1.tight_layout()

    fig1.savefig(

        output_dir
        / "gp_prediction_accuracy.png",

        dpi=150

    )

    # ======================================
    # Graph 2: Prediction uncertainty
    # ======================================

    ordered = predictions.sort_values(

        "predicted_cost"

    ).reset_index(drop=True)

    x = np.arange(
        len(ordered)
    )

    fig2, ax2 = plt.subplots(
        figsize=(12, 6)
    )

    ax2.fill_between(

        x,

        np.log1p(
            ordered["lower_95"].to_numpy()
        ),

        np.log1p(
            ordered["upper_95"].to_numpy()
        ),

        color="teal",

        alpha=0.20,

        label="Approximate 95% interval"

    )

    ax2.plot(

        x,

        np.log1p(
            ordered["predicted_cost"]
        ),

        color="teal",

        label="Predicted cost"

    )

    ax2.scatter(

        x,

        np.log1p(
            ordered["actual_cost"]
        ),

        color="black",

        s=12,

        alpha=0.5,

        label="Actual cost"

    )

    ax2.set_title(
        "GP - Prediction Uncertainty"
    )

    ax2.set_xlabel(
        "Test samples sorted by predicted cost"
    )

    ax2.set_ylabel(
        "log(1 + cost)"
    )

    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig2.tight_layout()

    fig2.savefig(

        output_dir
        / "gp_prediction_uncertainty.png",

        dpi=150

    )

    # ======================================
    # Graph 3: Scenario-wise prediction error
    # ======================================

    fig3, ax3 = plt.subplots(
        figsize=(10, 7)
    )

    scenario_errors.plot(

        kind="barh",

        color="teal",

        ax=ax3

    )

    ax3.set_title(
        "GP - Scenario-wise Prediction Error"
    )

    ax3.set_xlabel(
        "Mean Absolute Error"
    )

    ax3.grid(
        True,
        axis="x",
        alpha=0.3
    )

    fig3.tight_layout()

    fig3.savefig(

        output_dir
        / "gp_scenario_errors.png",

        dpi=150

    )

    # ======================================
    # Test candidate recommendations
    # ======================================

    print("\n" + "=" * 65)

    print("AI CANDIDATE RECOMMENDATIONS")

    print("=" * 65)

    # Reload saved model
    loaded_gp = GPCostModel.load(
        GP_MODEL_PATH
    )

    scenarios = get_scenarios()

    all_candidates = []

    if safe_gain_path.exists():

        for scenario in scenarios:

            print(
                f"\nScenario: {scenario.name}"
            )

            candidates = recommend_candidates(

                gp_model=loaded_gp,

                scenario=scenario,

                safe_gain_path=safe_gain_path

            )

            if candidates.empty:

                print(
                    "Decision: HOLD"
                )

                continue

            candidates["scenario"] = (
                scenario.name
            )

            all_candidates.append(
                candidates
            )

            columns = [

                "rank",

                "kp",

                "ki",

                "predicted_cost",

                "uncertainty_log",

                "ranking_score"

            ]

            print(

                candidates[columns]

                .round(6)

                .to_string(index=False)

            )

            best = candidates.iloc[0]

            print(

                f"Preferred Kp: "

                f"{best['kp']:.6f}"

            )

            print(

                f"Preferred Ki: "

                f"{best['ki']:.6f}"

            )

            print(

                "Status: PROPOSED ONLY"

            )

    else:

        print(
            "HOLD: Safe gain dataset missing."
        )

    # Save recommended candidates
    candidate_path = (

        output_dir

        / "gp_recommended_candidates.csv"

    )

    if all_candidates:

        candidate_df = pd.concat(

            all_candidates,

            ignore_index=True

        )

        candidate_df.to_csv(

            candidate_path,

            index=False

        )

    else:

        # Prevent stale recommendations
        # from previous executions

        pd.DataFrame(

            columns=[

                "scenario",

                "kp",

                "ki",

                "predicted_cost",

                "uncertainty_log",

                "ranking_score"

            ]

        ).to_csv(

            candidate_path,

            index=False

        )

        print(
            "\nNo admissible candidates recommended."
        )

    print("\nAI model test completed.")

    plt.show()


if __name__ == "__main__":

    main()
