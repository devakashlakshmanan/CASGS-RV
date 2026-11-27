
import numpy as np

from scipy.integrate import trapezoid

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    I_MAX,
    SETTLING_TOL
)


def count_violation_events(mask):

    mask = np.asarray(
        mask,
        dtype=bool
    )

    if len(mask) == 0:
        return 0

    # Count transitions into violation
    starts = mask & ~np.r_[
        False,
        mask[:-1]
    ]

    return int(np.sum(starts))


def evaluate(result):

    time = result["time"]
    voltage = result["voltage"]
    current = result["current"]

    scenario = result["scenario_config"]

    # Identify active disturbance timings
    starts = []
    ends = []

    if scenario.initial_load != scenario.final_load:

        starts.append(
            scenario.load_step_time
        )

        ends.append(
            scenario.load_step_time
            + scenario.load_ramp_time
        )

    if scenario.grid_sag_pu != 1.0:

        starts.append(
            scenario.grid_sag_start
        )

        ends.append(
            scenario.grid_sag_start
            + scenario.grid_sag_duration
        )

    evaluation_start = (
        min(starts) if starts else 0.0
    )

    recovery_start = (
        max(ends) if ends else 0.0
    )

    # Extract evaluation window
    mask = time >= evaluation_start

    if not np.any(mask):
        mask = np.ones(
            len(time),
            dtype=bool
        )

    post_time = time[mask]
    post_voltage = voltage[mask]

    post_error = (
        V_REF - post_voltage
    )

    # 1. Integral Absolute Error
    iae = float(
        trapezoid(
            np.abs(post_error),
            post_time
        )
    )

    # 2. Overshoot
    overshoot = max(
        0.0,
        float(
            np.max(post_voltage) - V_REF
        )
    )

    # 3. Undershoot
    undershoot = max(
        0.0,
        float(
            V_REF - np.min(post_voltage)
        )
    )

    # 4. Maximum voltage deviation
    max_deviation = float(
        np.max(
            np.abs(post_error)
        )
    )

    # 5. Peak actual current
    peak_current = float(
        np.max(np.abs(current))
    )

    # 6. Voltage constraint violations
    voltage_violation = (
        (voltage < V_MIN)
        | (voltage > V_MAX)
    )

    # 7. Current constraint violations
    current_violation = (
        np.abs(current) > I_MAX + 1e-6
    )

    voltage_events = count_violation_events(
        voltage_violation
    )

    current_events = count_violation_events(
        current_violation
    )

    violation_samples = int(
        np.sum(
            voltage_violation
            | current_violation
        )
    )

    # 8. Settling time after last disturbance
    settling_time = np.nan

    recovery_mask = (
        time >= recovery_start
    )

    recovery_time = time[recovery_mask]

    recovery_voltage = voltage[
        recovery_mask
    ]

    tolerance = (
        SETTLING_TOL * V_REF
    )

    # Require at least 20 ms in the band
    minimum_dwell = 0.020

    if (
        not result["tripped"]
        and len(recovery_time) > 0
    ):

        outside = np.where(
            np.abs(
                recovery_voltage - V_REF
            ) > tolerance
        )[0]

        if len(outside) == 0:
            candidate_index = 0

        else:
            candidate_index = (
                outside[-1] + 1
            )

        if candidate_index < len(
            recovery_time
        ):

            candidate_time = recovery_time[
                candidate_index
            ]

            dwell = (
                recovery_time[-1]
                - candidate_time
            )

            if dwell >= minimum_dwell:

                settling_time = max(
                    0.0,
                    candidate_time
                    - recovery_start
                )

    # 9. Empirical safety classification
    safe = (
        not result["tripped"]
        and voltage_events == 0
        and current_events == 0
        and np.isfinite(settling_time)
    )

    return {

        "scenario": result["scenario"],

        "kp": result["kp"],

        "ki": result["ki"],

        "iae": iae,

        "overshoot_v": overshoot,

        "undershoot_v": undershoot,

        "max_deviation_v":
            max_deviation,

        "peak_current_a":
            peak_current,

        "settling_time_ms":
            settling_time * 1000,

        "voltage_violation_events":
            voltage_events,

        "current_violation_events":
            current_events,

        "constraint_violations":
            voltage_events + current_events,

        "violation_samples":
            violation_samples,

        "tripped":
            result["tripped"],

        "safe": bool(safe)
    }
