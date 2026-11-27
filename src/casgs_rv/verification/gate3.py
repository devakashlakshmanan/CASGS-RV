
from pathlib import Path
from dataclasses import dataclass, asdict, replace
from datetime import datetime, timezone

import time

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    RLS_C_MIN,
    RLS_C_MAX,
    RLS_MAX_ESTIMATE_AGE_S,
    TWIN_MAX_RMSE_V,
    TWIN_MAX_ERROR_V,
    REPLAY_C_VARIATION,
    REPLAY_NOISE_SEEDS,
    REPLAY_MIN_IMPROVEMENT_PCT,
    REPLAY_COST_EPSILON,
    GATE3_LOG_PATH
)

from casgs_rv.simulation.simulation import simulate

from casgs_rv.evaluation.metrics import evaluate

from casgs_rv.evaluation.cost_function import calculate_cost


@dataclass
class Gate3Result:

    decision: str

    passed: bool

    kp: float = None

    ki: float = None

    estimated_capacitance_f: float = None

    twin_rmse_v: float = None

    twin_max_error_v: float = None

    mean_improvement_pct: float = None

    worst_improvement_pct: float = None

    passed_cases: int = 0

    total_cases: int = 0

    reason: str = ""

    latency_ms: float = 0.0


class ReplayVerificationGate:

    def __init__(self):

        self.last_replay_records = []

        self.last_trust_replay = None

        self.last_candidate_replay = None

    def verify(
        self,
        event,
        gate2_result,
        estimated_capacitance,
        rls_converged,
        estimate_age_s
    ):

        start_time = time.perf_counter()

        self.last_replay_records = []

        self.last_trust_replay = None

        self.last_candidate_replay = None

        twin_rmse = None

        twin_max_error = None

        improvements = []

        passed_cases = 0

        total_cases = 0

        def finish(decision, passed, reason):

            return Gate3Result(

                decision=decision,

                passed=passed,

                kp=gate2_result.kp,

                ki=gate2_result.ki,

                estimated_capacitance_f=(
                    estimated_capacitance
                ),

                twin_rmse_v=twin_rmse,

                twin_max_error_v=twin_max_error,

                mean_improvement_pct=(

                    float(np.mean(improvements))

                    if improvements else None

                ),

                worst_improvement_pct=(

                    float(np.min(improvements))

                    if improvements else None

                ),

                passed_cases=passed_cases,

                total_cases=total_cases,

                reason=reason,

                latency_ms=(

                    time.perf_counter()
                    - start_time

                ) * 1000

            )

        # ==================================
        # Check 1: Gate 2 verification
        # ==================================

        if not gate2_result.passed:

            return finish(

                "HOLD",

                False,

                "Gate 2 did not pass."

            )

        kp = gate2_result.kp

        ki = gate2_result.ki

        if kp is None or ki is None:

            return finish(
                "HOLD", False,
                "Candidate gains unavailable."
            )

        if not np.isfinite([kp, ki]).all():

            return finish(
                "HOLD", False,
                "Invalid candidate gains."
            )

        if not (

            KP_MIN <= kp <= KP_MAX

            and KI_MIN <= ki <= KI_MAX

        ):

            return finish(
                "HOLD", False,
                "Candidate outside gain bounds."
            )

        # ==================================
        # Check 2: Recorded event validity
        # ==================================

        if not event.complete or event.tripped:

            return finish(

                "HOLD",

                False,

                "Recorded event incomplete or tripped."

            )

        # ==================================
        # Check 3: RLS estimate validity
        # ==================================

        if not rls_converged:

            return finish(

                "HOLD",

                False,

                "RLS estimate not converged."

            )

        if estimated_capacitance is None:

            return finish(
                "HOLD", False,
                "Capacitance estimate unavailable."
            )

        if not np.isfinite(
            estimated_capacitance
        ):

            return finish(
                "HOLD", False,
                "Invalid capacitance estimate."
            )

        if not (

            RLS_C_MIN

            <= estimated_capacitance

            <= RLS_C_MAX

        ):

            return finish(
                "HOLD", False,
                "Capacitance outside estimator bounds."
            )

        if (

            estimate_age_s is None

            or not np.isfinite(estimate_age_s)

            or estimate_age_s < 0

            or estimate_age_s > RLS_MAX_ESTIMATE_AGE_S

        ):

            return finish(
                "HOLD", False,
                "RLS estimate stale or invalid."
            )

        # ==================================
        # Check 4: Digital twin trust replay
        # ==================================

        twin_scenario = replace(

            event.scenario,

            capacitance=estimated_capacitance

        )

        try:

            trust_replay = simulate(

                kp=event.existing_kp,

                ki=event.existing_ki,

                scenario=twin_scenario,

                dt=event.dt

            )

        except Exception as exc:

            return finish(

                "HOLD",

                False,

                f"Twin simulation failed: {exc}"

            )

        self.last_trust_replay = trust_replay

        if trust_replay["tripped"]:

            return finish(

                "HOLD",

                False,

                "Digital twin tripped during trust replay."

            )

        twin_time = trust_replay["time"]

        if (

            len(twin_time) < 2

            or twin_time[-1] < event.time[-1] - 1e-9

        ):

            return finish(
                "HOLD", False,
                "Incomplete twin replay."
            )

        twin_voltage = np.interp(

            event.time,

            twin_time,

            trust_replay["measured_voltage"]

        )

        residual = (

            event.measured_voltage

            - twin_voltage

        )

        twin_rmse = float(

            np.sqrt(np.mean(residual ** 2))

        )

        twin_max_error = float(

            np.max(np.abs(residual))

        )

        if (

            not np.isfinite(
                [twin_rmse, twin_max_error]
            ).all()

            or twin_rmse > TWIN_MAX_RMSE_V

            or twin_max_error > TWIN_MAX_ERROR_V

        ):

            return finish(

                "HOLD",

                False,

                "Digital twin trust verification failed."

            )

        # ==================================
        # Check 5: Robust replay conditions
        # ==================================

        capacitance_factors = [

            1.0 - REPLAY_C_VARIATION,

            1.0,

            1.0 + REPLAY_C_VARIATION

        ]

        total_cases = (

            len(capacitance_factors)

            * len(REPLAY_NOISE_SEEDS)

        )

        for factor in capacitance_factors:

            test_capacitance = (

                estimated_capacitance * factor

            )

            if not (

                RLS_C_MIN

                <= test_capacitance

                <= RLS_C_MAX

            ):

                return finish(

                    "HOLD",

                    False,

                    "Robustness envelope outside model bounds."

                )

            for seed in REPLAY_NOISE_SEEDS:

                replay_scenario = replace(

                    event.scenario,

                    capacitance=test_capacitance,

                    seed=seed

                )

                # Existing and candidate gains
                # use identical replay conditions.

                try:

                    existing = simulate(

                        kp=event.existing_kp,

                        ki=event.existing_ki,

                        scenario=replay_scenario,

                        dt=event.dt

                    )

                    candidate = simulate(

                        kp=kp,

                        ki=ki,

                        scenario=replay_scenario,

                        dt=event.dt

                    )

                    existing_metrics = evaluate(
                        existing
                    )

                    candidate_metrics = evaluate(
                        candidate
                    )

                    existing_cost = calculate_cost(

                        existing_metrics,

                        existing_metrics,

                        duration=replay_scenario.duration

                    )

                    candidate_cost = calculate_cost(

                        candidate_metrics,

                        existing_metrics,

                        duration=replay_scenario.duration

                    )

                except Exception as exc:

                    return finish(

                        "HOLD",

                        False,

                        f"Robust replay failed: {exc}"

                    )

                if not np.isfinite([

                    existing_cost,

                    candidate_cost

                ]).all():

                    return finish(
                        "HOLD", False,
                        "Invalid replay cost."
                    )

                improvement = (

                    (existing_cost - candidate_cost)

                    / max(

                        existing_cost,

                        REPLAY_COST_EPSILON

                    )

                ) * 100

                improvements.append(
                    improvement
                )

                # Candidate must satisfy all
                # empirical safety constraints.

                candidate_safe = bool(

                    candidate_metrics["safe"]

                    and not candidate["tripped"]

                    and candidate_metrics[
                        "constraint_violations"
                    ] == 0

                )

                improved = bool(

                    improvement

                    >= REPLAY_MIN_IMPROVEMENT_PCT

                )

                case_passed = bool(

                    candidate_safe and improved

                )

                if case_passed:

                    passed_cases += 1

                self.last_replay_records.append({

                    "capacitance_factor": factor,

                    "capacitance_f": test_capacitance,

                    "seed": seed,

                    "existing_cost": existing_cost,

                    "candidate_cost": candidate_cost,

                    "improvement_pct": improvement,

                    "existing_iae":
                        existing_metrics["iae"],

                    "candidate_iae":
                        candidate_metrics["iae"],

                    "existing_settling_ms":
                        existing_metrics[
                            "settling_time_ms"
                        ],

                    "candidate_settling_ms":
                        candidate_metrics[
                            "settling_time_ms"
                        ],

                    "candidate_violations":
                        candidate_metrics[
                            "constraint_violations"
                        ],

                    "candidate_tripped":
                        candidate["tripped"],

                    "candidate_safe":
                        candidate_safe,

                    "passed": case_passed

                })

                if (

                    factor == 1.0

                    and seed == REPLAY_NOISE_SEEDS[0]

                ):

                    self.last_candidate_replay = (
                        candidate
                    )

        # ==================================
        # Final Gate 3 decision
        # ==================================

        if passed_cases != total_cases:

            return finish(

                "HOLD",

                False,

                "Candidate failed one or more robust replay cases."

            )

        return finish(

            "APPROVE",

            True,

            "Twin trusted and all robustness cases passed."

        )


def log_gate3_decision(
    result,
    scenario="Unknown",
    log_path=GATE3_LOG_PATH
):

    log_path = Path(log_path)

    log_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    record = {

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "scenario": scenario,

        **asdict(result)

    }

    df = pd.DataFrame([record])

    write_header = (

        not log_path.exists()

        or log_path.stat().st_size == 0

    )

    df.to_csv(

        log_path,

        mode="a",

        header=write_header,

        index=False

    )
