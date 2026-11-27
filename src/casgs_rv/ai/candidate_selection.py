
import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    GP_BETA,
    TOP_CANDIDATES
)


def scenario_features(scenario):

    return {

        "initial_load_w":
            scenario.initial_load,

        "final_load_w":
            scenario.final_load,

        "grid_sag_pu":
            scenario.grid_sag_pu,

        "noise_std_v":
            scenario.noise_std,

        "sensor_delay_s":
            scenario.sensor_delay,

        "capacitance_f":
            scenario.capacitance,

        "load_step_time_s":
            scenario.load_step_time,

        "load_ramp_time_s":
            scenario.load_ramp_time,

        "grid_sag_start_s":
            scenario.grid_sag_start,

        "grid_sag_duration_s":
            scenario.grid_sag_duration,

        "duration_s":
            scenario.duration

    }


def recommend_candidates(

    gp_model,

    scenario,

    safe_gain_path="results/safe_gains.csv",

    beta=GP_BETA,

    top_n=TOP_CANDIDATES

):

    if beta < 0:

        raise ValueError(
            "Beta must be non-negative."
        )

    if top_n <= 0:

        raise ValueError(
            "Candidate count must be positive."
        )

    # Load empirically admissible gains
    safe_gains = pd.read_csv(
        safe_gain_path
    )

    if safe_gains.empty:

        print(
            "HOLD: No admissible gains available."
        )

        return pd.DataFrame()

    # Verify stored admissibility labels
    if "globally_safe" not in safe_gains:

        raise ValueError(
            "Missing admissibility labels."
        )

    valid = (

        safe_gains["globally_safe"]

        .astype(str)

        .str.lower()

        .eq("true")

    )

    safe_gains = safe_gains.loc[
        valid
    ].copy()

    safe_gains = safe_gains.drop_duplicates(
        subset=["kp", "ki"]
    )

    if safe_gains.empty:

        return pd.DataFrame()

    # Prepare operating conditions
    conditions = scenario_features(
        scenario
    )

    # Generate candidate AI inputs
    records = []

    for row in safe_gains.itertuples(
        index=False
    ):

        record = {

            "kp": row.kp,

            "ki": row.ki

        }

        record.update(
            conditions
        )

        records.append(record)

    candidate_df = pd.DataFrame(
        records
    )

    # Predict cost and uncertainty
    predictions = gp_model.predict(
        candidate_df
    )

    # Combine gains and predictions
    ranked = pd.concat(

        [

            candidate_df.reset_index(
                drop=True
            ),

            predictions.reset_index(
                drop=True
            )

        ],

        axis=1

    )

    # Reject out-of-domain predictions
    ranked = ranked.loc[

        ~ranked["out_of_domain"]

    ].copy()

    if ranked.empty:

        print(
            "HOLD: No candidates within "
            "the GP training domain."
        )

        return ranked

    # Conservative uncertainty-aware score
    ranked["ranking_score"] = (

        ranked["mean_log"]

        + beta * ranked["uncertainty_log"]

    )

    # Sort candidates
    ranked = ranked.sort_values(

        "ranking_score",

        ascending=True

    ).reset_index(drop=True)

    # Select best candidates
    shortlisted = ranked.head(
        top_n
    ).copy()

    shortlisted.insert(

        0,

        "rank",

        np.arange(
            1,
            len(shortlisted) + 1
        )

    )

    return shortlisted
