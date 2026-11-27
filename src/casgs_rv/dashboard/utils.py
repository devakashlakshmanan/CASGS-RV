
from pathlib import Path
from dataclasses import replace

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    STARTUP_KP,
    STARTUP_KI,
    REFINED_SAFE_GAIN_PATH,
    RLS_MAX_ESTIMATE_AGE_S
)

from casgs_rv.pipeline.autonomous_approval import (
    AutonomousApprovalPipeline
)

from casgs_rv.simulation.protected_simulation import (
    simulate_protected
)

from casgs_rv.evaluation.metrics import evaluate


ROOT = Path(__file__).resolve().parents[3]

RESULTS = ROOT / "results" / "refined"


def load_csv(relative_path):

    path = RESULTS / relative_path

    if not path.exists():
        alt = ROOT / 'results' / relative_path
        if alt.exists():
            path = alt
        else:
            return pd.DataFrame()

    try:
        return pd.read_csv(path)

    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def run_dashboard_simulation(
    pipeline,
    scenario,
    test_seed=2029
):

    # Stage 1:
    # Fresh autonomous approval experiment.

    observed = replace(
        scenario,
        duration=0.30
    )

    approval = pipeline.evaluate(observed)

    approved_result = pipeline.approved_result

    candidate_audit = pd.DataFrame(
        pipeline.candidate_records
    )

    replay_cases = pd.DataFrame(
        pipeline.replay_records
    )

    genuine_approval = bool(
        approval["decision"] == "APPROVE"
        and approved_result is not None
        and approved_result.passed
        and approved_result.decision == "APPROVE"
    )

    if not genuine_approval:
        approved_result = None

    # Stage 2:
    # Separate subsequent test simulation.

    test_scenario = replace(
        scenario,
        seed=int(test_seed),
        duration=0.80,
        load_step_time=0.50,
        grid_sag_start=0.55
    )

    common = dict(
        scenario=test_scenario,
        initial_kp=STARTUP_KP,
        initial_ki=STARTUP_KI,
        safe_gain_path=REFINED_SAFE_GAIN_PATH,
        deployment_time=0.10
    )

    baseline = simulate_protected(
        gate3_result=None,
        **common
    )

    adaptive = simulate_protected(
        gate3_result=approved_result,
        **common
    )

    baseline_metrics = evaluate(baseline)

    adaptive_metrics = evaluate(adaptive)

    improvement = np.nan

    old_iae = baseline_metrics["iae"]

    new_iae = adaptive_metrics["iae"]

    if (
        not baseline_metrics["tripped"]
        and not adaptive_metrics["tripped"]
        and np.isfinite(old_iae)
        and np.isfinite(new_iae)
        and old_iae > 1e-8
    ):
        improvement = (
            (old_iae - new_iae)
            / old_iae * 100
        )

    # Conservative real-time screening.
    # This does not authorize deployment.

    conservative_age = (
        float(
            approval.get(
                "estimate_age_s",
                np.inf
            )
        )
        +
        float(
            approval.get(
                "execution_time_s",
                np.inf
            )
        )
    )

    real_time_eligible = bool(
        genuine_approval
        and np.isfinite(conservative_age)
        and conservative_age
        <= RLS_MAX_ESTIMATE_AGE_S
    )

    kp = np.asarray(adaptive["kp_history"])

    ki = np.asarray(adaptive["ki_history"])

    gain_updates = int(
        (
            (np.abs(np.diff(kp)) > 1e-8)
            |
            (np.abs(np.diff(ki)) > 1e-8)
        ).sum()
    )

    target_reached = False

    if genuine_approval:

        target_reached = bool(
            np.isclose(
                kp[-1],
                approved_result.kp,
                atol=1e-8,
                rtol=0
            )
            and
            np.isclose(
                ki[-1],
                approved_result.ki,
                atol=1e-8,
                rtol=0
            )
        )

    return {
        "scenario": test_scenario,
        "approval": approval,
        "candidate_audit": candidate_audit,
        "replay_cases": replay_cases,
        "baseline": baseline,
        "adaptive": adaptive,
        "baseline_metrics": baseline_metrics,
        "adaptive_metrics": adaptive_metrics,
        "iae_improvement_pct": improvement,
        "gain_updates": gain_updates,
        "target_reached": target_reached,
        "real_time_eligible": real_time_eligible,
        "conservative_age_s": conservative_age,
        "deployment_log": pd.DataFrame(
            adaptive.get(
                "deployment_history", []
            )
        ),
        "runtime_log": pd.DataFrame(
            adaptive.get(
                "runtime_history", []
            )
        )
    }
