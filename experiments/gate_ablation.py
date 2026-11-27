
from dataclasses import replace
from itertools import product

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    STARTUP_KP,
    STARTUP_KI,
    DT,
    REFINED_SAFE_GAIN_PATH,
    REFINED_UNSAFE_GAIN_PATH,
    REFINED_GP_MODEL_PATH,
    REFINED_GAIN_SAMPLES_PATH,
    ABLATION_TOP_CANDIDATES,
    ABLATION_VALIDATION_SEEDS,
    ABLATION_MIN_IMPROVEMENT_PCT
)

from casgs_rv.ai.gp_model import GPCostModel

from casgs_rv.verification.gate1 import (
    SafeGainGate,
    Gate1Result
)

from casgs_rv.verification.gate2 import (
    CertaintyGate,
    Gate2Result
)

from casgs_rv.verification.gate3 import (
    ReplayVerificationGate
)

from casgs_rv.estimation.sensor_health import SensorStatus

from casgs_rv.ai.candidate_selection import (
    scenario_features
)

from casgs_rv.estimation.event_recorder import record_event

from casgs_rv.simulation.simulation import simulate

from casgs_rv.evaluation.metrics import evaluate

from experiments.final_benchmark import (
    get_final_scenarios
)


CONFIGURATIONS = {

    "Full CASGS-RV":
        (True, True, True),

    "Without Gate 1":
        (False, True, True),

    "Without Gate 2":
        (True, False, True),

    "Without Gate 3":
        (True, True, False),

    "Without All Gates":
        (False, False, False)

}


class GateAblationStudy:

    def __init__(self):

        self.gp = GPCostModel.load(
            REFINED_GP_MODEL_PATH
        )

        self.gate1 = SafeGainGate(

            safe_path=REFINED_SAFE_GAIN_PATH,

            unsafe_path=REFINED_UNSAFE_GAIN_PATH,

            allow_projection=False

        )

        self.gate2 = CertaintyGate()

        self.gate3 = ReplayVerificationGate()

        self.samples = pd.read_csv(

            REFINED_GAIN_SAMPLES_PATH

        )[["kp", "ki"]].drop_duplicates()

    def select_candidates(self, scenario):

        candidates = self.samples.copy()

        features = scenario_features(
            scenario
        )

        for name, value in features.items():

            candidates[name] = value

        predictions = self.gp.predict(
            candidates
        ).reset_index(drop=True)

        ranked = pd.concat(

            [

                candidates.reset_index(drop=True),

                predictions

            ],

            axis=1

        )

        ranked = ranked.loc[

            np.isfinite(
                ranked["predicted_cost"]
            )

            &

            np.isfinite(
                ranked["uncertainty_log"]
            )

        ].copy()

        ranked = ranked.loc[

            ~(
                np.isclose(
                    ranked["kp"],
                    STARTUP_KP,
                    atol=1e-8,
                    rtol=0
                )

                &

                np.isclose(
                    ranked["ki"],
                    STARTUP_KI,
                    atol=1e-8,
                    rtol=0
                )
            )

        ]

        ranked = ranked.sort_values(
            "predicted_cost"
        )

        # Common GP-ranked candidate pool.

        selected = ranked.head(
            ABLATION_TOP_CANDIDATES
        ).copy()

        selected["candidate_source"] = (
            "GP_TOP_RANKED"
        )

        # Add one safe-region member
        # and one non-member to improve
        # gate-specific diagnostic coverage.

        safe_candidate = None

        rejected_candidate = None

        for _, row in ranked.iterrows():

            result = self.gate1.verify(

                float(row["kp"]),

                float(row["ki"])

            )

            if result.passed:

                if safe_candidate is None:

                    safe_candidate = row.copy()

                    safe_candidate[
                        "candidate_source"
                    ] = "SAFE_REGION_PROBE"

            else:

                if rejected_candidate is None:

                    rejected_candidate = row.copy()

                    rejected_candidate[
                        "candidate_source"
                    ] = "REGION_REJECTED_PROBE"

            if (

                safe_candidate is not None

                and rejected_candidate is not None

            ):

                break

        extras = [

            row for row in [

                safe_candidate,

                rejected_candidate

            ]

            if row is not None

        ]

        if extras:

            selected = pd.concat(

                [

                    selected,

                    pd.DataFrame(extras)

                ],

                ignore_index=True

            )

        return selected.drop_duplicates(

            subset=["kp", "ki"]

        ).reset_index(drop=True)

    def evaluate_gates(
        self,
        scenario,
        event,
        candidate
    ):

        kp = float(candidate["kp"])

        ki = float(candidate["ki"])

        # -----------------------------
        # Gate 1: Safe region membership
        # -----------------------------

        g1 = self.gate1.verify(kp, ki)

        # Gate 2 must be evaluated even
        # when Gate 1 rejects a candidate.
        #
        # Preserve the actual distance
        # from the sampled unsafe region.

        distance = self.gate1.distance_from_unsafe(
            kp, ki
        )

        counterfactual_g1 = Gate1Result(

            decision="COUNTERFACTUAL_ONLY",

            passed=True,

            proposed_kp=kp,

            proposed_ki=ki,

            verified_kp=kp,

            verified_ki=ki,

            unsafe_distance=distance,

            reason="Offline gate isolation"

        )

        sensor = SensorStatus(

            measured_voltage=float(
                event.measured_voltage[-1]
            ),

            noise_std=scenario.noise_std,

            delay_s=scenario.sensor_delay,

            sample_age_s=(
                DT + scenario.sensor_delay
            ),

            residual_v=0.5,

            data_available=event.complete

        )

        # -----------------------------
        # Gate 2: Certainty assessment
        # -----------------------------

        g2 = self.gate2.verify(

            gate1_result=counterfactual_g1,

            uncertainty_log=float(

                candidate["uncertainty_log"]

            ),

            sensor_status=sensor,

            out_of_domain=bool(

                candidate["out_of_domain"]

            )

        )

        # -----------------------------
        # Gate 3: Replay verification
        # -----------------------------
        #
        # Isolate the replay mechanism.
        #
        # Use known simulated capacitance
        # and an ideal fresh estimate.
        #
        # This is NOT a genuine autonomous
        # RLS approval experiment.

        counterfactual_g2 = Gate2Result(

            decision="COUNTERFACTUAL_ONLY",

            passed=True,

            kp=kp,

            ki=ki,

            reason="Offline gate isolation"

        )

        g3 = self.gate3.verify(

            event=event,

            gate2_result=counterfactual_g2,

            estimated_capacitance=(
                scenario.capacitance
            ),

            rls_converged=True,

            estimate_age_s=0.0

        )

        return {

            "gate1_passed": bool(g1.passed),

            "gate1_reason": g1.reason,

            "gate2_passed": bool(g2.passed),

            "gate2_reason": g2.reason,

            "gp_certainty": g2.gp_certainty,

            "region_certainty":
                g2.region_certainty,

            "sensor_certainty":
                g2.sensor_certainty,

            "overall_certainty":
                g2.overall_certainty,

            "gate3_passed": bool(g3.passed),

            "gate3_reason": g3.reason,

            "replay_mean_improvement_pct":
                g3.mean_improvement_pct,

            "replay_worst_improvement_pct":
                g3.worst_improvement_pct,

            "replay_passed_cases":
                g3.passed_cases,

            "replay_total_cases":
                g3.total_cases,

            "twin_rmse_v":
                g3.twin_rmse_v,

            "gate1_latency_ms":
                g1.latency_ms,

            "gate2_latency_ms":
                g2.latency_ms,

            "gate3_latency_ms":
                g3.latency_ms

        }

    def validate_candidate(
        self,
        scenario,
        candidate
    ):

        kp = float(candidate["kp"])

        ki = float(candidate["ki"])

        records = []

        # Independent replay conditions:
        # capacitance variation of +/- 10%
        # and new noise seeds.

        conditions = product(

            [0.90, 1.00, 1.10],

            ABLATION_VALIDATION_SEEDS

        )

        for factor, seed in conditions:

            test = replace(

                scenario,

                capacitance=(
                    scenario.capacitance * factor
                ),

                seed=seed,

                duration=0.35

            )

            baseline = evaluate(

                simulate(

                    kp=STARTUP_KP,

                    ki=STARTUP_KI,

                    scenario=test

                )

            )

            proposed = evaluate(

                simulate(

                    kp=kp,

                    ki=ki,

                    scenario=test

                )

            )

            improvement = np.nan

            if (

                not baseline["tripped"]

                and not proposed["tripped"]

                and np.isfinite(baseline["iae"])

                and np.isfinite(proposed["iae"])

                and baseline["iae"] > 1e-8

            ):

                improvement = (

                    (
                        baseline["iae"]
                        - proposed["iae"]
                    )

                    / baseline["iae"]

                    * 100

                )

            records.append({

                "capacitance_factor": factor,

                "capacitance_f": test.capacitance,

                "seed": seed,

                "baseline_safe": baseline["safe"],

                "candidate_safe": proposed["safe"],

                "baseline_tripped":
                    baseline["tripped"],

                "candidate_tripped":
                    proposed["tripped"],

                "candidate_violations":
                    proposed["constraint_violations"],

                "baseline_iae": baseline["iae"],

                "candidate_iae": proposed["iae"],

                "iae_improvement_pct": improvement

            })

        df = pd.DataFrame(records)

        safe = bool(

            df["candidate_safe"].all()

        )

        improvements = df[
            "iae_improvement_pct"
        ]

        beneficial = bool(

            safe

            and improvements.notna().all()

            and (

                improvements
                >= ABLATION_MIN_IMPROVEMENT_PCT

            ).all()

        )

        summary = {

            "independent_safe": safe,

            "independent_beneficial": beneficial,

            "independent_cases": len(df),

            "independent_safe_cases":

                int(df["candidate_safe"].sum()),

            "independent_trips":

                int(df["candidate_tripped"].sum()),

            "independent_violations":

                int(
                    df["candidate_violations"].sum()
                ),

            "mean_iae_improvement_pct":

                improvements.mean(),

            "worst_iae_improvement_pct":

                improvements.min()

        }

        return summary, records

    def run(self):

        scenarios = get_final_scenarios()

        for scenario, category in scenarios:

            scenario = replace(

                scenario,

                duration=0.30

            )

            print(

                f"\nScenario: {scenario.name}"

            )

            event_result = simulate(

                kp=STARTUP_KP,

                ki=STARTUP_KI,

                scenario=scenario

            )

            event = record_event(
                event_result
            )

            candidates = self.select_candidates(
                scenario
            )

            for index, candidate in (
                candidates.iterrows()
            ):

                candidate_id = (

                    f"{scenario.name}_{index + 1}"

                )

                print(

                    f"  Candidate {index + 1}"

                    f"/{len(candidates)}"

                )

                gate_results = self.evaluate_gates(

                    scenario,

                    event,

                    candidate

                )

                validation, cases = (
                    self.validate_candidate(

                        scenario,

                        candidate

                    )
                )

                record = {

                    "candidate_id": candidate_id,

                    "scenario": scenario.name,

                    "category": category,

                    "candidate_source":

                        candidate["candidate_source"],

                    "kp": float(candidate["kp"]),

                    "ki": float(candidate["ki"]),

                    "predicted_cost":

                        float(candidate["predicted_cost"]),

                    "uncertainty_log":

                        float(candidate["uncertainty_log"]),

                    "out_of_domain":

                        bool(candidate["out_of_domain"]),

                    **gate_results,

                    **validation

                }

                decisions = []

                for name, enabled in (
                    CONFIGURATIONS.items()
                ):

                    gate_flags = [

                        record["gate1_passed"],

                        record["gate2_passed"],

                        record["gate3_passed"]

                    ]

                    accepted = all(

                        passed or not active

                        for passed, active

                        in zip(gate_flags, enabled)

                    )

                    decisions.append({

                        **record,

                        "configuration": name,

                        "accepted": accepted,

                        "unsafe_acceptance": (

                            accepted

                            and not record[
                                "independent_safe"
                            ]

                        ),

                        "beneficial_rejection": (

                            not accepted

                            and record[
                                "independent_beneficial"
                            ]

                        ),

                        "beneficial_acceptance": (

                            accepted

                            and record[
                                "independent_beneficial"
                            ]

                        )

                    })

                case_records = [

                    {

                        "candidate_id": candidate_id,

                        "scenario": scenario.name,

                        "kp": record["kp"],

                        "ki": record["ki"],

                        **case

                    }

                    for case in cases

                ]

                yield record, decisions, case_records


def summarize_ablation(df):

    records = []

    for name, group in df.groupby(

        "configuration",

        sort=False

    ):

        accepted = group.loc[
            group["accepted"]
        ]

        total = len(group)

        unsafe = int(

            group["unsafe_acceptance"].sum()

        )

        beneficial = int(

            group["beneficial_acceptance"].sum()

        )

        records.append({

            "configuration": name,

            "total_candidates": total,

            "accepted_candidates": len(accepted),

            "rejected_candidates":

                total - len(accepted),

            "acceptance_rate_pct":

                len(accepted) / total * 100,

            "unsafe_acceptances": unsafe,

            "unsafe_acceptance_rate_pct": (

                unsafe / len(accepted) * 100

                if len(accepted)

                else np.nan

            ),

            "beneficial_acceptances": beneficial,

            "beneficial_rejections":

                int(
                    group["beneficial_rejection"].sum()
                ),

            "accepted_candidate_trips":

                int(
                    accepted["independent_trips"].sum()
                ),

            "accepted_candidate_violations":

                int(
                    accepted[
                        "independent_violations"
                    ].sum()
                ),

            "mean_accepted_iae_improvement_pct":

                accepted[
                    "mean_iae_improvement_pct"
                ].mean()

        })

    return pd.DataFrame(records)


def calculate_gate_contributions(df):

    full = df.loc[

        df["configuration"] == "Full CASGS-RV"

    ].set_index("candidate_id")

    records = []

    for gate in [1, 2, 3]:

        removed = df.loc[

            df["configuration"]
            == f"Without Gate {gate}"

        ].set_index("candidate_id")

        newly_accepted = removed.loc[

            removed["accepted"]

            & ~full["accepted"]

        ]

        records.append({

            "removed_gate": f"Gate {gate}",

            "additional_acceptances":

                len(newly_accepted),

            "additional_unsafe_acceptances":

                int(

                    newly_accepted[
                        "unsafe_acceptance"
                    ].sum()

                ),

            "additional_beneficial_acceptances":

                int(

                    newly_accepted[
                        "beneficial_acceptance"
                    ].sum()

                ),

            "additional_validation_trips":

                int(

                    newly_accepted[
                        "independent_trips"
                    ].sum()

                ),

            "additional_constraint_violations":

                int(

                    newly_accepted[
                        "independent_violations"
                    ].sum()

                )

        })

    return pd.DataFrame(records)
