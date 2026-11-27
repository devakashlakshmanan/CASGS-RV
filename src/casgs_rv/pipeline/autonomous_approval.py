
from dataclasses import asdict, replace
from time import perf_counter

import numpy as np

from casgs_rv.core.config import (
    STARTUP_KP,
    STARTUP_KI,
    REFINED_SAFE_GAIN_PATH,
    REFINED_UNSAFE_GAIN_PATH,
    REFINED_GP_MODEL_PATH,
    AI_IDENTIFICATION_DURATION_S,
    AI_VALIDATION_DURATION_S,
    AI_APPROVAL_MAX_CANDIDATES,
    RLS_MAX_ESTIMATE_AGE_S,
    GAIN_MATCH_TOL,
    DT
)

from casgs_rv.simulation.simulation import simulate

from casgs_rv.ai.gp_model import GPCostModel

from casgs_rv.ai.candidate_selection import (
    recommend_candidates,
    scenario_features
)

from casgs_rv.estimation.noise_robust_rls import (
    estimate_from_measurements
)

from casgs_rv.estimation.independent_validation import (
    validate_capacitance
)

from casgs_rv.estimation.event_recorder import record_event

from casgs_rv.estimation.sensor_health import SensorStatus

from casgs_rv.verification.gate1 import SafeGainGate

from casgs_rv.verification.gate2 import CertaintyGate

from casgs_rv.verification.gate3 import ReplayVerificationGate

from casgs_rv.control.controller import PIController

from casgs_rv.deployment.gain_deployment import GainDeploymentManager


class AutonomousApprovalPipeline:

    def __init__(self):

        self.gp = GPCostModel.load(
            REFINED_GP_MODEL_PATH
        )

        self.gate1 = SafeGainGate(
            safe_path=REFINED_SAFE_GAIN_PATH,
            unsafe_path=REFINED_UNSAFE_GAIN_PATH
        )

        self.gate2 = CertaintyGate()

        self.gate3 = ReplayVerificationGate()

        self.controller = PIController(
            kp=STARTUP_KP,
            ki=STARTUP_KI
        )

        self.manager = GainDeploymentManager(
            controller=self.controller,
            safe_gain_path=REFINED_SAFE_GAIN_PATH
        )

        self.candidate_records = []

        self.replay_records = []

        self.approved_result = None

    def evaluate(self, scenario):

        start_time = perf_counter()

        self.candidate_records = []

        self.replay_records = []

        self.approved_result = None

        summary = {

            "scenario": scenario.name,

            "seed": scenario.seed,

            "decision": "HOLD",

            "stage": "INITIALIZATION",

            "reason": "",

            "active_kp": STARTUP_KP,

            "active_ki": STARTUP_KI,

            "approved_kp": None,

            "approved_ki": None,

            "rls_converged": False,

            "independent_passed": False,

            "fresh": False,

            "candidates_evaluated": 0

        }

        def finish(stage, reason,
                   decision="HOLD"):

            summary.update({

                "stage": stage,

                "reason": reason,

                "decision": decision,

                "execution_time_s":
                    perf_counter() - start_time

            })

            return summary

        # ==================================
        # 1. Verify startup gains
        # ==================================

        startup = self.gate1.verify(
            STARTUP_KP,
            STARTUP_KI
        )

        if not startup.passed:

            return finish(
                "STARTUP",
                "Startup gains not verified."
            )

        # ==================================
        # 2. Record the original disturbance
        # ==================================

        original_result = simulate(

            kp=STARTUP_KP,

            ki=STARTUP_KI,

            scenario=scenario

        )

        if original_result["tripped"]:

            return finish(
                "EVENT",
                "Original disturbance caused trip."
            )

        event = record_event(
            original_result
        )

        if not event.complete:

            return finish(
                "EVENT",
                "Incomplete recorded event."
            )

        # ==================================
        # 3. Capacitance identification
        # ==================================

        identification = replace(

            scenario,

            name="Identification",

            initial_load=6000,

            final_load=18000,

            load_step_time=0.025,

            load_ramp_time=0.001,

            grid_sag_pu=1.0,

            duration=(
                AI_IDENTIFICATION_DURATION_S
            ),

            seed=scenario.seed + 1000

        )

        identification_result = simulate(

            kp=STARTUP_KP,

            ki=STARTUP_KI,

            scenario=identification

        )

        if identification_result["tripped"]:

            return finish(
                "RLS",
                "Identification event tripped."
            )

        estimator, _, age = (
            estimate_from_measurements(

                identification_result,

                sensor_delay_s=(
                    scenario.sensor_delay
                )

            )
        )

        estimated_c = estimator.capacitance

        summary.update({

            "estimated_capacitance_f":
                estimated_c,

            "rls_converged":
                estimator.converged,

            "rls_updates":
                estimator.update_count,

            "rls_covariance":
                estimator.covariance,

            "identification_age_s": age

        })

        if not estimator.converged:

            return finish(
                "RLS",
                "RLS convergence not confirmed."
            )

        # ==================================
        # 4. Independent validation
        # ==================================

        validation = replace(

            identification,

            name="Independent Validation",

            initial_load=18000,

            final_load=6000,

            duration=(
                AI_VALIDATION_DURATION_S
            ),

            seed=scenario.seed + 2000

        )

        validation_result = simulate(

            kp=STARTUP_KP,

            ki=STARTUP_KI,

            scenario=validation

        )

        independent = validate_capacitance(

            validation_result,

            estimated_c,

            sensor_delay_s=(
                scenario.sensor_delay
            )

        )

        total_age = (

            age

            + validation_result["time"][-1]

        )

        fresh = bool(

            np.isfinite(total_age)

            and total_age
            <= RLS_MAX_ESTIMATE_AGE_S

        )

        summary.update({

            "independent_passed":
                independent.passed,

            "independent_residual":
                independent.normalized_residual,

            "independent_windows":
                independent.informative_windows,

            "estimate_age_s":
                total_age,

            "fresh": fresh

        })

        if not independent.passed:

            return finish(
                "INDEPENDENT_VALIDATION",
                independent.reason
            )

        if not fresh:

            return finish(
                "FRESHNESS",
                "Capacitance estimate is stale."
            )

        # ==================================
        # 5. Generate genuine AI candidates
        # ==================================

        estimated_scenario = replace(

            scenario,

            capacitance=estimated_c

        )

        candidates = recommend_candidates(

            gp_model=self.gp,

            scenario=estimated_scenario,

            safe_gain_path=(
                REFINED_SAFE_GAIN_PATH
            ),

            top_n=AI_APPROVAL_MAX_CANDIDATES

        )

        summary["candidates_generated"] = (
            len(candidates)
        )

        if candidates.empty:

            return finish(
                "GP",
                "No in-domain AI candidates."
            )

        # ==================================
        # 6. Simulated sensor diagnostics
        # ==================================

        sensor = SensorStatus(

            measured_voltage=float(
                validation_result[
                    "measured_voltage"
                ][-1]
            ),

            noise_std=scenario.noise_std,

            delay_s=scenario.sensor_delay,

            sample_age_s=(
                DT + scenario.sensor_delay
            ),

            residual_v=0.5,

            data_available=True

        )

        last_stage = "GP"

        last_reason = (
            "No eligible alternative gains."
        )

        # ==================================
        # 7. Evaluate all three gates
        # ==================================

        for row in candidates.itertuples(
            index=False
        ):

            summary["candidates_evaluated"] += 1

            candidate = {

                "scenario": scenario.name,

                "seed": scenario.seed,

                "rank": row.rank,

                "proposed_kp": row.kp,

                "proposed_ki": row.ki,

                "decision": "HOLD"

            }

            # Skip unchanged gain pairs.

            if np.allclose(

                [row.kp, row.ki],

                [STARTUP_KP, STARTUP_KI],

                atol=GAIN_MATCH_TOL,

                rtol=0.0

            ):

                candidate["reason"] = (
                    "Candidate equals startup gains."
                )

                self.candidate_records.append(
                    candidate
                )

                continue

            # ==============================
            # GATE 1
            # ==============================

            result1 = self.gate1.verify(

                row.kp,

                row.ki

            )

            candidate.update({

                "gate1_decision":
                    result1.decision,

                "gate1_reason":
                    result1.reason,

                "gate1_latency_ms":
                    result1.latency_ms,

                "unsafe_distance":
                    result1.unsafe_distance

            })

            if not result1.passed:

                last_stage = "GATE1"

                last_reason = result1.reason

                candidate["reason"] = (
                    last_reason
                )

                self.candidate_records.append(
                    candidate
                )

                continue

            # Recalculate prediction for
            # the exact verified gain pair.

            features = scenario_features(
                estimated_scenario
            )

            features.update({

                "kp": result1.verified_kp,

                "ki": result1.verified_ki

            })

            prediction = self.gp.predict(
                features
            ).iloc[0]

            candidate.update({

                "verified_kp":
                    result1.verified_kp,

                "verified_ki":
                    result1.verified_ki,

                "predicted_cost":
                    prediction["predicted_cost"],

                "uncertainty_log":
                    prediction["uncertainty_log"]

            })

            # ==============================
            # GATE 2
            # ==============================

            result2 = self.gate2.verify(

                gate1_result=result1,

                uncertainty_log=float(
                    prediction["uncertainty_log"]
                ),

                sensor_status=sensor,

                out_of_domain=bool(
                    prediction["out_of_domain"]
                )

            )

            candidate.update({

                "gate2_decision":
                    result2.decision,

                "gate2_reason":
                    result2.reason,

                "gate2_latency_ms":
                    result2.latency_ms,

                "gp_certainty":
                    result2.gp_certainty,

                "region_certainty":
                    result2.region_certainty,

                "sensor_certainty":
                    result2.sensor_certainty,

                "overall_certainty":
                    result2.overall_certainty,

                "limiting_factor":
                    result2.limiting_factor

            })

            if not result2.passed:

                last_stage = "GATE2"

                last_reason = result2.reason

                candidate["reason"] = (
                    last_reason
                )

                self.candidate_records.append(
                    candidate
                )

                continue

            # ==============================
            # GATE 3
            # ==============================

            result3 = self.gate3.verify(

                event=event,

                gate2_result=result2,

                estimated_capacitance=(
                    estimated_c
                ),

                rls_converged=(

                    estimator.converged

                    and independent.passed

                ),

                estimate_age_s=total_age

            )

            candidate.update(
                asdict(result3)
            )

            candidate["gate3_decision"] = (
                result3.decision
            )

            candidate["gate3_latency_ms"] = (
                result3.latency_ms
            )

            for record in (
                self.gate3.last_replay_records
            ):

                self.replay_records.append({

                    "scenario": scenario.name,

                    "event_seed": scenario.seed,

                    "rank": row.rank,

                    "kp": result3.kp,

                    "ki": result3.ki,

                    **record

                })

            if not result3.passed:

                last_stage = "GATE3"

                last_reason = result3.reason

                self.candidate_records.append(
                    candidate
                )

                continue

            # ==============================
            # 8. Check deployment feasibility
            # ==============================

            start_index = (
                self.manager.find_verified_index(

                    STARTUP_KP,

                    STARTUP_KI

                )
            )

            target_index = (
                self.manager.find_verified_index(

                    result3.kp,

                    result3.ki

                )
            )

            path = None

            if (

                start_index is not None

                and target_index is not None

            ):

                path = (
                    self.manager.find_transition_path(

                        start_index,

                        target_index

                    )
                )

            if not path:

                candidate["decision"] = "HOLD"

                candidate["reason"] = (
                    "No verified transition path."
                )

                last_stage = "DEPLOYMENT_PATH"

                last_reason = candidate["reason"]

                self.candidate_records.append(
                    candidate
                )

                continue

            # Genuine Gate 3 approval.
            # No synthetic approval object.

            self.approved_result = result3

            self.candidate_records.append(
                candidate
            )

            summary.update({

                "approved_kp":
                    result3.kp,

                "approved_ki":
                    result3.ki,

                "approved_rank":
                    row.rank,

                "overall_certainty":
                    result2.overall_certainty,

                "twin_rmse_v":
                    result3.twin_rmse_v,

                "mean_improvement_pct":
                    result3.mean_improvement_pct,

                "worst_improvement_pct":
                    result3.worst_improvement_pct,

                "passed_replay_cases":
                    result3.passed_cases,

                "total_replay_cases":
                    result3.total_cases,

                "replay_latency_ms":
                    result3.latency_ms

            })

            return finish(

                "APPROVED",

                result3.reason,

                decision="APPROVE"

            )

        return finish(
            last_stage,
            last_reason
        )
