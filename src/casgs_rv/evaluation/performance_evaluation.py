
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    KP_BASE,
    KI_BASE,
    BENCHMARK_DEPLOYMENT_TIME_S
)

from casgs_rv.simulation.simulation import simulate
from casgs_rv.simulation.protected_simulation import simulate_protected
from casgs_rv.evaluation.metrics import evaluate

from casgs_rv.verification.gate3 import Gate3Result

from casgs_rv.control.baseline_controllers import (
    manual_pi,
    GainScheduledPI,
    get_pso_gains,
    UnfilteredGP
)

from experiments.benchmark_scenarios import (
    get_benchmark_scenarios
)


METHODS = [

    "Manual PI",

    "Gain-Scheduled PI",

    "PSO PI",

    "Unfiltered GP",

    "CASGS-RV"

]


def load_gate3_approvals():

    path = Path(
        "results/gate3_ai_results.csv"
    )

    approvals = {}

    if not path.exists():

        return approvals

    df = pd.read_csv(path)

    required = {

        "scenario",

        "decision",

        "passed",

        "kp",

        "ki"

    }

    if not required.issubset(df.columns):

        return approvals

    approved = df.loc[

        df["decision"].eq("APPROVE")

        & df["passed"]
        .astype(str)
        .str.lower()
        .eq("true")

    ].dropna(
        subset=["kp", "ki"]
    )

    for row in approved.itertuples():

        if row.scenario in approvals:

            continue

        if not np.isfinite([
            row.kp, row.ki
        ]).all():

            continue

        approvals[row.scenario] = Gate3Result(

            decision="APPROVE",

            passed=True,

            kp=float(row.kp),

            ki=float(row.ki),

            reason=(
                "Historical replay approval "
                "for benchmark experiment."
            )

        )

    return approvals


def run_benchmark():

    scenarios = get_benchmark_scenarios()

    print("Loading controller baselines...")

    scheduler = GainScheduledPI()

    unfiltered_gp = UnfilteredGP()

    pso_kp, pso_ki = get_pso_gains()

    approvals = load_gate3_approvals()

    print(

        "Historical Gate 3 approvals:",

        len(approvals)

    )

    records = []

    waveforms = []

    audit_logs = []

    total = len(scenarios) * len(METHODS)

    completed = 0

    for item in scenarios:

        scenario = item["scenario"]

        category = item["category"]

        for method in METHODS:

            start = perf_counter()

            approval = None

            deployment_count = 0

            selection_status = "FIXED"

            if method == "Manual PI":

                kp, ki = manual_pi()

                result = simulate(

                    kp=kp,

                    ki=ki,

                    scenario=scenario

                )

            elif method == "Gain-Scheduled PI":

                kp, ki = scheduler.select_gains(
                    scenario
                )

                result = simulate(

                    kp=kp,

                    ki=ki,

                    scenario=scenario

                )

                selection_status = "LOOKUP"

            elif method == "PSO PI":

                result = simulate(

                    kp=pso_kp,

                    ki=pso_ki,

                    scenario=scenario

                )

                selection_status = "OFFLINE_PSO"

            elif method == "Unfiltered GP":

                kp, ki = unfiltered_gp.select_gains(
                    scenario
                )

                result = simulate(

                    kp=kp,

                    ki=ki,

                    scenario=scenario

                )

                selection_status = "UNFILTERED"

            elif method == "CASGS-RV":

                approval = approvals.get(
                    item["approval_key"]
                )

                result = simulate_protected(

                    scenario=scenario,

                    gate3_result=approval,

                    deployment_time=(
                        BENCHMARK_DEPLOYMENT_TIME_S
                    )

                )

                deployment_count = sum(

                    entry["decision"] in (
                        "DEPLOYING",
                        "COMPLETE"
                    )

                    for entry in
                    result["deployment_history"]

                )

                selection_status = (

                    "HISTORICAL_APPROVAL"

                    if approval is not None

                    else "HOLD"

                )

                for entry in result[
                    "runtime_history"
                ]:

                    audit_logs.append({

                        "scenario": scenario.name,

                        "seed": scenario.seed,

                        **entry

                    })

            elapsed = perf_counter() - start

            metrics = evaluate(result)

            records.append({

                "method": method,

                "category": category,

                "seed": scenario.seed,

                "selection_status":
                    selection_status,

                "approval_available":
                    approval is not None,

                "deployment_count":
                    deployment_count,

                "final_safety_state":
                    result.get(
                        "final_safety_state",
                        "NOT_APPLICABLE"
                    ),

                "execution_time_s": elapsed,

                "completed_duration_s":
                    float(result["time"][-1]),

                "planned_duration_s":
                    scenario.duration,

                **metrics

            })

            # Save representative waveforms
            # using the first random seed.

            if scenario.seed == 42:

                waveforms.append({

                    "method": method,

                    "scenario": scenario.name,

                    "time": result["time"],

                    "voltage": result["voltage"],

                    "current": result["current"]

                })

            completed += 1

            print(

                f"[{completed}/{total}] "

                f"{scenario.name} | "

                f"{method} | "

                f"Trip: {metrics['tripped']}"

            )

    return (

        pd.DataFrame(records),

        waveforms,

        pd.DataFrame(audit_logs)

    )


def summarize_results(results):

    summary = []

    for method, group in results.groupby(
        "method"
    ):

        completed = group.loc[

            ~group["tripped"]

        ]

        summary.append({

            "method": method,

            "total_runs": len(group),

            "completed_runs": len(completed),

            "trip_count": int(
                group["tripped"].sum()
            ),

            "safe_runs": int(
                group["safe"].sum()
            ),

            "safe_run_rate_pct":
                100.0 * group["safe"].mean(),

            "mean_iae_completed":
                completed["iae"].mean(),

            "mean_settling_ms":
                completed[
                    "settling_time_ms"
                ].mean(),

            "mean_overshoot_v":
                completed[
                    "overshoot_v"
                ].mean(),

            "mean_undershoot_v":
                completed[
                    "undershoot_v"
                ].mean(),

            "worst_voltage_deviation_v":
                group[
                    "max_deviation_v"
                ].max(),

            "peak_current_a":
                group["peak_current_a"].max(),

            "total_constraint_violations":
                group[
                    "constraint_violations"
                ].sum(),

            "unsettled_completed_runs":
                int(completed[
                    "settling_time_ms"
                ].isna().sum())

        })

    return pd.DataFrame(summary)


def calculate_paired_improvements(results):

    keys = [

        "scenario",

        "category",

        "seed"

    ]

    baseline = results.loc[

        results["method"].eq("Manual PI")

        & ~results["tripped"]

    ].copy()

    proposed = results.loc[

        results["method"].eq("CASGS-RV")

        & ~results["tripped"]

    ].copy()

    paired = baseline.merge(

        proposed,

        on=keys,

        suffixes=("_baseline", "_proposed")

    )

    output = []

    for metric in [

        "iae",

        "settling_time_ms",

        "overshoot_v",

        "undershoot_v",

        "max_deviation_v"

    ]:

        old = paired[
            metric + "_baseline"
        ]

        new = paired[
            metric + "_proposed"
        ]

        valid = (

            np.isfinite(old)

            & np.isfinite(new)

            & (old > 1e-8)

        )

        improvement = (

            (old[valid] - new[valid])

            / old[valid]

        ) * 100

        output.append({

            "metric": metric,

            "paired_runs": int(valid.sum()),

            "mean_improvement_pct":
                improvement.mean(),

            "median_improvement_pct":
                improvement.median()

        })

    return pd.DataFrame(output)
