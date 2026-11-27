
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    KP_BASE,
    KI_BASE,
    STARTUP_KP,
    STARTUP_KI,
    PSO_MODEL_PATH,
    REFINED_SAFE_GAIN_PATH,
    REFINED_TRAINING_DATA_PATH,
    REFINED_GAIN_SAMPLES_PATH,
    FINAL_BENCHMARK_SEEDS,
    FINAL_BENCHMARK_DURATION_S,
    FINAL_BENCHMARK_LOAD_TIME_S,
    FINAL_BENCHMARK_GRID_TIME_S,
    FINAL_BENCHMARK_DEPLOYMENT_TIME_S,
    GAIN_MATCH_TOL
)

from casgs_rv.plant.disturbances import (
    DisturbanceScenario,
    get_scenarios
)

from casgs_rv.control.baseline_controllers import (
    GainScheduledPI,
    get_pso_gains
)

from casgs_rv.ai.candidate_selection import (
    scenario_features
)

from casgs_rv.pipeline.autonomous_approval import (
    AutonomousApprovalPipeline
)

from casgs_rv.simulation.simulation import simulate

from casgs_rv.simulation.protected_simulation import (
    simulate_protected
)

from casgs_rv.evaluation.metrics import evaluate


METHODS = [

    "Manual PI",

    "Verified Startup PI",

    "Gain-Scheduled PI",

    "PSO PI",

    "Unfiltered GP",

    "CASGS-RV"

]


def get_final_scenarios():

    known = get_scenarios()

    held_out = [

        DisturbanceScenario(

            name="Unseen Medium Load",

            initial_load=9000,

            final_load=18000,

            capacitance=0.0018,

            noise_std=0.3

        ),

        DisturbanceScenario(

            name="Unseen Grid Dip",

            initial_load=15000,

            final_load=24000,

            grid_sag_pu=0.90,

            capacitance=0.0023

        ),

        DisturbanceScenario(

            name="Unseen Combined Conditions",

            initial_load=6000,

            final_load=21000,

            grid_sag_pu=0.90,

            noise_std=0.4,

            sensor_delay=0.0005,

            capacitance=0.0017

        )

    ]

    return (

        [(s, "Known") for s in known]

        +

        [(s, "Held-out") for s in held_out]

    )


def select_unfiltered_gains(
    gp,
    scenario,
    gain_samples
):

    features = scenario_features(
        scenario
    )

    candidates = gain_samples.copy()

    for name, value in features.items():

        candidates[name] = value

    predictions = gp.predict(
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

    ]

    if ranked.empty:

        return (

            STARTUP_KP,

            STARTUP_KI,

            "HOLD_NO_PREDICTION",

            False

        )

    best = ranked.sort_values(

        "predicted_cost"

    ).iloc[0]

    return (

        float(best["kp"]),

        float(best["ki"]),

        "GP_SELECTED",

        bool(best["out_of_domain"])

    )


def count_gain_updates(result):

    if "kp_history" not in result:

        return 0

    kp = np.asarray(
        result["kp_history"]
    )

    ki = np.asarray(
        result["ki_history"]
    )

    changes = (

        (np.abs(np.diff(kp))
         > GAIN_MATCH_TOL)

        |

        (np.abs(np.diff(ki))
         > GAIN_MATCH_TOL)

    )

    return int(
        changes.sum()
    )


def run_benchmark():

    if not Path(PSO_MODEL_PATH).exists():

        raise FileNotFoundError(

            "Cached PSO model missing. "

            "Complete the original PSO "

            "benchmark first."

        )

    pipeline = AutonomousApprovalPipeline()

    scheduler = GainScheduledPI(

        dataset_path=(
            REFINED_TRAINING_DATA_PATH
        )

    )

    gain_samples = pd.read_csv(

        REFINED_GAIN_SAMPLES_PATH

    )[["kp", "ki"]].drop_duplicates()

    pso_kp, pso_ki = get_pso_gains(

        force_retrain=False

    )

    scenarios = get_final_scenarios()

    for index, (original, category) in enumerate(

        scenarios,

        start=1

    ):

        print(

            f"\n[{index}/{len(scenarios)}] "

            f"{original.name} | {category}"

        )

        # Approval is generated using
        # a separate observed-event simulation.

        observed = replace(

            original,

            duration=0.30

        )

        approval = pipeline.evaluate(
            observed
        )

        approved_result = (
            pipeline.approved_result
        )

        approval_record = {

            "category": category,

            **approval

        }

        print(

            "CASGS-RV approval:",

            approval["decision"],

            "|", approval["reason"]

        )

        scheduled_kp, scheduled_ki = (

            scheduler.select_gains(
                observed
            )

        )

        gp_kp, gp_ki, gp_status, gp_ood = (

            select_unfiltered_gains(

                pipeline.gp,

                observed,

                gain_samples

            )

        )

        fixed_methods = {

            "Manual PI": (

                KP_BASE,

                KI_BASE

            ),

            "Gain-Scheduled PI": (

                scheduled_kp,

                scheduled_ki

            ),

            "PSO PI": (

                pso_kp,

                pso_ki

            ),

            "Unfiltered GP": (

                gp_kp,

                gp_ki

            )

        }

        for seed in FINAL_BENCHMARK_SEEDS:

            scenario = replace(

                original,

                seed=seed,

                duration=(
                    FINAL_BENCHMARK_DURATION_S
                ),

                load_step_time=(
                    FINAL_BENCHMARK_LOAD_TIME_S
                ),

                grid_sag_start=(
                    FINAL_BENCHMARK_GRID_TIME_S
                )

            )

            for method in METHODS:

                start = perf_counter()

                selection_status = "FIXED"

                out_of_domain = False

                supervisory_protection = False

                if method == "CASGS-RV":

                    result = simulate_protected(

                        scenario=scenario,

                        gate3_result=(
                            approved_result
                        ),

                        deployment_time=(
                            FINAL_BENCHMARK_DEPLOYMENT_TIME_S
                        ),

                        initial_kp=STARTUP_KP,

                        initial_ki=STARTUP_KI,

                        safe_gain_path=(
                            REFINED_SAFE_GAIN_PATH
                        )

                    )

                    selection_status = (
                        approval["decision"]
                    )

                    supervisory_protection = True

                elif method == "Verified Startup PI":

                    result = simulate_protected(

                        scenario=scenario,

                        gate3_result=None,

                        initial_kp=STARTUP_KP,

                        initial_ki=STARTUP_KI,

                        safe_gain_path=(
                            REFINED_SAFE_GAIN_PATH
                        )

                    )

                    supervisory_protection = True

                else:

                    kp, ki = fixed_methods[
                        method
                    ]

                    result = simulate(

                        kp=kp,

                        ki=ki,

                        scenario=scenario

                    )

                    if method == "Unfiltered GP":

                        selection_status = (
                            gp_status
                        )

                        out_of_domain = gp_ood

                    elif method == "Gain-Scheduled PI":

                        selection_status = (
                            "SCHEDULE_SELECTED"
                        )

                elapsed = (
                    perf_counter() - start
                )

                metrics = evaluate(
                    result
                )

                updates = count_gain_updates(
                    result
                )

                final_kp = float(

                    result["kp_history"][-1]

                    if "kp_history" in result

                    else result["kp"]

                )

                final_ki = float(

                    result["ki_history"][-1]

                    if "ki_history" in result

                    else result["ki"]

                )

                record = {

                    **metrics,

                    "method": method,

                    "category": category,

                    "seed": seed,

                    "selection_status":
                        selection_status,

                    "gp_out_of_domain":
                        out_of_domain,

                    "supervisory_protection":
                        supervisory_protection,

                    "gain_updates": updates,

                    "final_kp": final_kp,

                    "final_ki": final_ki,

                    "execution_time_s": elapsed,

                    "approval_time_s": (

                        approval["execution_time_s"]

                        if method == "CASGS-RV"

                        else 0.0

                    ),

                    "completed_duration_s":

                        float(result["time"][-1]),

                    "planned_duration_s":

                        scenario.duration,

                    "final_safety_state":

                        result.get(

                            "final_safety_state",

                            "HARD_PROTECTION_ONLY"

                        ),

                    "deployment_mode":

                        "OFFLINE_SIMULATION"

                }

                print(

                    f"{seed} | {method} | "

                    f"Safe={metrics['safe']} | "

                    f"Trip={metrics['tripped']} | "

                    f"Updates={updates}"

                )

                yield (

                    record,

                    result,

                    approval_record

                )


def summarize_benchmark(df):

    records = []

    for method, group in df.groupby(
        "method",
        sort=False
    ):

        completed = group.loc[

            ~group["tripped"]

        ]

        records.append({

            "method": method,

            "total_runs": len(group),

            "completed_runs": len(completed),

            "safe_runs": int(
                group["safe"].sum()
            ),

            "safe_run_rate_pct":

                group["safe"].mean() * 100,

            "trip_count": int(
                group["tripped"].sum()
            ),

            "total_constraint_violations":

                int(
                    group[
                        "constraint_violations"
                    ].sum()
                ),

            "mean_iae_completed":

                completed["iae"].mean(),

            "mean_settling_ms":

                completed[
                    "settling_time_ms"
                ].mean(),

            "mean_overshoot_v":

                completed["overshoot_v"].mean(),

            "mean_undershoot_v":

                completed["undershoot_v"].mean(),

            "worst_voltage_deviation_v":

                group["max_deviation_v"].max(),

            "peak_current_a":

                group["peak_current_a"].max(),

            "unsettled_completed_runs":

                int(

                    completed[
                        "settling_time_ms"
                    ].isna().sum()

                ),

            "total_gain_updates":

                int(group["gain_updates"].sum())

        })

    return pd.DataFrame(records)


def calculate_paired_improvements(df):

    keys = [

        "scenario",

        "category",

        "seed"

    ]

    proposed = df.loc[

        df["method"] == "CASGS-RV"

    ]

    records = []

    for method in METHODS:

        if method == "CASGS-RV":

            continue

        baseline = df.loc[

            df["method"] == method

        ]

        pairs = baseline.merge(

            proposed,

            on=keys,

            suffixes=("_base", "_casgs"),

            validate="one_to_one"

        )

        completed = pairs.loc[

            ~pairs["tripped_base"]

            &

            ~pairs["tripped_casgs"]

        ]

        for metric in [

            "iae",

            "settling_time_ms",

            "overshoot_v",

            "undershoot_v",

            "max_deviation_v",

            "peak_current_a"

        ]:

            old = completed[
                f"{metric}_base"
            ]

            new = completed[
                f"{metric}_casgs"
            ]

            valid = (

                np.isfinite(old)

                & np.isfinite(new)

                & (old > 1e-8)

            )

            improvement = (

                (old[valid] - new[valid])

                / old[valid]

                * 100

            )

            records.append({

                "baseline": method,

                "metric": metric,

                "total_pairs": len(pairs),

                "both_completed_pairs":

                    len(completed),

                "valid_metric_pairs":

                    int(valid.sum()),

                "mean_improvement_pct":

                    improvement.mean(),

                "median_improvement_pct":

                    improvement.median(),

                "baseline_only_trips":

                    int((

                        pairs["tripped_base"]

                        & ~pairs["tripped_casgs"]

                    ).sum()),

                "casgs_only_trips":

                    int((

                        ~pairs["tripped_base"]

                        & pairs["tripped_casgs"]

                    ).sum())

            })

    return pd.DataFrame(records)
