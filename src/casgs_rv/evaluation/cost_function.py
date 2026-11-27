
import numpy as np

from casgs_rv.core.config import (
    I_MAX,
    W_IAE,
    W_SETTLING,
    W_OVERSHOOT,
    W_CURRENT,
    LAMBDA_PENALTY,
    TRIP_PENALTY,
    IAE_FLOOR,
    SETTLING_FLOOR_MS,
    OVERSHOOT_FLOOR_V
)


def calculate_cost(
    metrics,
    baseline_metrics,
    duration=0.30
):

    # Maximum observation time
    duration_ms = duration * 1000

    # --------------------------------------
    # 1. Normalize Integral Absolute Error
    # --------------------------------------

    iae_reference = max(
        baseline_metrics["iae"],
        IAE_FLOOR
    )

    iae_normalized = (
        metrics["iae"]
        / iae_reference
    )

    # --------------------------------------
    # 2. Normalize settling time
    # --------------------------------------

    settling = metrics[
        "settling_time_ms"
    ]

    baseline_settling = baseline_metrics[
        "settling_time_ms"
    ]

    # Penalize failure to establish settling
    if not np.isfinite(settling):

        settling = duration_ms

    if not np.isfinite(
        baseline_settling
    ):

        baseline_settling = duration_ms

    settling_reference = max(
        baseline_settling,
        SETTLING_FLOOR_MS
    )

    settling_normalized = (
        settling
        / settling_reference
    )

    # --------------------------------------
    # 3. Normalize voltage overshoot
    # --------------------------------------

    overshoot_reference = max(
        baseline_metrics["overshoot_v"],
        OVERSHOOT_FLOOR_V
    )

    overshoot_normalized = (
        metrics["overshoot_v"]
        / overshoot_reference
    )

    # --------------------------------------
    # 4. Normalize peak current
    # --------------------------------------

    current_normalized = (
        metrics["peak_current_a"]
        / I_MAX
    )

    # --------------------------------------
    # 5. Constraint violation penalty
    # --------------------------------------

    violation_penalty = (
        LAMBDA_PENALTY
        * metrics["constraint_violations"]
    )

    # --------------------------------------
    # 6. Calculate weighted cost
    # --------------------------------------

    cost = (

        W_IAE * iae_normalized

        + W_SETTLING * settling_normalized

        + W_OVERSHOOT * overshoot_normalized

        + W_CURRENT * current_normalized

        + violation_penalty

    )

    # Additional penalty for protection trips
    if metrics["tripped"]:

        cost += TRIP_PENALTY

    return float(cost)
