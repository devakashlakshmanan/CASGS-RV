
from dataclasses import replace

import numpy as np

from casgs_rv.core.config import (
    STARTUP_KP,
    STARTUP_KI,
    REFINED_SAFE_GAIN_PATH,
    RLS_MAX_ESTIMATE_AGE_S,
    GAIN_MATCH_TOL,
    KP_RATE_LIMIT,
    KI_RATE_LIMIT,
    GAIN_UPDATE_INTERVAL_S,
    BUMPLESS_TOL_A,
    E2E_DURATION_S,
    E2E_DEPLOYMENT_TIME_S,
    E2E_DISTURBANCE_TIME_S,
    E2E_GRID_SAG_TIME_S
)

from casgs_rv.simulation.protected_simulation import (
    simulate_protected
)

from casgs_rv.evaluation.metrics import evaluate


def prepare_test_scenario(
    scenario,
    seed
):

    return replace(

        scenario,

        duration=E2E_DURATION_S,

        load_step_time=(
            E2E_DISTURBANCE_TIME_S
        ),

        grid_sag_start=(
            E2E_GRID_SAG_TIME_S
        ),

        seed=seed

    )


def check_real_time_eligibility(
    approval
):

    if approval["decision"] != "APPROVE":

        return False, float("inf")

    age = float(
        approval.get(
            "estimate_age_s",
            float("inf")
        )
    )

    execution_time = float(
        approval.get(
            "execution_time_s",
            float("inf")
        )
    )

    # Conservative screening:
    # include total measured computation time.

    total_age = age + execution_time

    eligible = bool(

        np.isfinite(total_age)

        and total_age
        <= RLS_MAX_ESTIMATE_AGE_S

    )

    return eligible, total_age


def run_protected(
    scenario,
    approved_result=None
):

    return simulate_protected(

        scenario=scenario,

        gate3_result=approved_result,

        deployment_time=(
            E2E_DEPLOYMENT_TIME_S
        ),

        initial_kp=STARTUP_KP,

        initial_ki=STARTUP_KI,

        safe_gain_path=(
            REFINED_SAFE_GAIN_PATH
        )

    )


def deployment_statistics(
    result,
    approved_result
):

    kp = np.asarray(
        result["kp_history"],
        dtype=float
    )

    ki = np.asarray(
        result["ki_history"],
        dtype=float
    )

    time = np.asarray(
        result["time"],
        dtype=float
    )

    changed = (

        (np.abs(np.diff(kp))
         > GAIN_MATCH_TOL)

        |

        (np.abs(np.diff(ki))
         > GAIN_MATCH_TOL)

    )

    indices = (
        np.flatnonzero(changed) + 1
    )

    max_kp_change = (

        float(np.max(np.abs(np.diff(kp))))

        if len(kp) > 1 else 0.0

    )

    max_ki_change = (

        float(np.max(np.abs(np.diff(ki))))

        if len(ki) > 1 else 0.0

    )

    history = result.get(
        "deployment_history",
        []
    )

    max_jump = max(

        [

            abs(float(
                record.get(
                    "output_jump_a",
                    0.0
                )
            ))

            for record in history

        ],

        default=0.0

    )

    rate_limits_passed = bool(

        max_kp_change
        <= KP_RATE_LIMIT
        * GAIN_UPDATE_INTERVAL_S
        + GAIN_MATCH_TOL

        and

        max_ki_change
        <= KI_RATE_LIMIT
        * GAIN_UPDATE_INTERVAL_S
        + GAIN_MATCH_TOL

    )

    interval_passed = bool(

        len(indices) < 2

        or np.all(

            np.diff(time[indices])

            >= GAIN_UPDATE_INTERVAL_S
            - 1e-8

        )

    )

    target_reached = False

    target_reached_before_event = False

    target_reach_time = None

    if approved_result is not None:

        matches = (

            np.isclose(

                kp,

                approved_result.kp,

                atol=GAIN_MATCH_TOL,

                rtol=0.0

            )

            &

            np.isclose(

                ki,

                approved_result.ki,

                atol=GAIN_MATCH_TOL,

                rtol=0.0

            )

        )

        matched_indices = (
            np.flatnonzero(matches)
        )

        target_reached = bool(
            len(matched_indices)
        )

        if target_reached:

            target_reach_time = float(

                time[matched_indices[0]]

            )

            target_reached_before_event = (

                target_reach_time
                < E2E_DISTURBANCE_TIME_S

            )

    return {

        "gain_updates": len(indices),

        "initial_kp": float(kp[0]),

        "initial_ki": float(ki[0]),

        "final_kp": float(kp[-1]),

        "final_ki": float(ki[-1]),

        "max_kp_change":
            max_kp_change,

        "max_ki_change":
            max_ki_change,

        "max_output_jump_a":
            max_jump,

        "rate_limits_passed":
            rate_limits_passed,

        "update_interval_passed":
            interval_passed,

        "bumpless_passed": bool(

            max_jump <= BUMPLESS_TOL_A

        ),

        "target_reached":
            target_reached,

        "target_reached_before_event":
            target_reached_before_event,

        "target_reach_time_s":
            target_reach_time

    }


def paired_improvement(
    baseline,
    adaptive,
    metric
):

    if (
        baseline["tripped"]
        or adaptive["tripped"]
    ):

        return np.nan

    old = baseline.get(
        metric,
        np.nan
    )

    new = adaptive.get(
        metric,
        np.nan
    )

    if (

        not np.isfinite(old)

        or not np.isfinite(new)

        or abs(old) <= 1e-8

    ):

        return np.nan

    return float(

        (old - new)
        / abs(old)
        * 100

    )


def evaluate_pair(
    scenario,
    approval,
    approved_result,
    seed
):

    test_scenario = (
        prepare_test_scenario(
            scenario,
            seed
        )
    )

    # Fixed verified startup controller.
    # Runtime protection remains enabled.

    baseline_result = run_protected(

        test_scenario,

        approved_result=None

    )

    genuine_approval = bool(

        approval["decision"] == "APPROVE"

        and approved_result is not None

        and approved_result.passed

        and approved_result.decision
        == "APPROVE"

    )

    candidate = (

        approved_result

        if genuine_approval

        else None

    )

    # Offline simulation experiment.
    # This is not real-time deployment.

    adaptive_result = run_protected(

        test_scenario,

        approved_result=candidate

    )

    baseline_metrics = evaluate(
        baseline_result
    )

    adaptive_metrics = evaluate(
        adaptive_result
    )

    deployment = (
        deployment_statistics(

            adaptive_result,

            candidate

        )
    )

    real_time_eligible, age = (
        check_real_time_eligibility(
            approval
        )
    )

    record = {

        "scenario": scenario.name,

        "seed": seed,

        "approval_decision":
            approval["decision"],

        "approval_stage":
            approval["stage"],

        "approval_reason":
            approval["reason"],

        "genuine_approval":
            genuine_approval,

        "deployment_mode":
            "OFFLINE_SIMULATION",

        "real_time_eligible":
            real_time_eligible,

        "conservative_estimate_age_s":
            age,

        "real_time_decision": (

            "ELIGIBLE_FOR_FURTHER_CHECKS"

            if real_time_eligible

            else "HOLD"

        ),

        **deployment,

        "baseline_safe":
            baseline_metrics["safe"],

        "adaptive_safe":
            adaptive_metrics["safe"],

        "baseline_tripped":
            baseline_metrics["tripped"],

        "adaptive_tripped":
            adaptive_metrics["tripped"],

        "baseline_violations":
            baseline_metrics[
                "constraint_violations"
            ],

        "adaptive_violations":
            adaptive_metrics[
                "constraint_violations"
            ],

        "final_safety_state":
            adaptive_result[
                "final_safety_state"
            ],

        "ai_locked":
            adaptive_result["ai_locked"]

    }

    metric_names = [

        "iae",

        "settling_time_ms",

        "overshoot_v",

        "undershoot_v",

        "max_deviation_v",

        "peak_current_a"

    ]

    for metric in metric_names:

        record[f"baseline_{metric}"] = (

            baseline_metrics[metric]

        )

        record[f"adaptive_{metric}"] = (

            adaptive_metrics[metric]

        )

        record[
            f"improvement_{metric}_pct"
        ] = paired_improvement(

            baseline_metrics,

            adaptive_metrics,

            metric

        )

    if genuine_approval:

        record["deployment_test_passed"] = (

            deployment["target_reached"]

            and deployment[
                "target_reached_before_event"
            ]

            and deployment[
                "rate_limits_passed"
            ]

            and deployment[
                "update_interval_passed"
            ]

            and deployment[
                "bumpless_passed"
            ]

            and adaptive_metrics["safe"]

        )

    else:

        record["deployment_test_passed"] = (

            deployment["gain_updates"] == 0

        )

    return (

        record,

        baseline_result,

        adaptive_result

    )
