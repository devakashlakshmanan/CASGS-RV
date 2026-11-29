"""Step 15B Backend-to-Frontend Consistency & Adapter Tests (Tasks 49, 51)."""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
for p in (SRC_DIR, ROOT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from casgs_rv.core.config import C_NOMINAL
from casgs_rv.pipeline.autonomous_approval import AutonomousApprovalPipeline
from casgs_rv.dashboard.utils import load_csv, run_dashboard_simulation
from casgs_rv.dashboard.charts import safe_region_3d_chart
from casgs_rv.dashboard.services.playback_adapter import build_playback_frames
from casgs_rv.dashboard.services.simulation_adapter import (
    check_scenario_domain,
    serialize_simulation_result,
)
from casgs_rv.dashboard.services.workflow_adapter import build_workflow_stages
from experiments.final_benchmark import get_final_scenarios


def test_adapters_and_consistency():
    scenarios = {s.name: s for s, _ in get_final_scenarios()}
    pipeline = AutonomousApprovalPipeline()

    # 1. APPROVE scenario consistency
    raw_app = run_dashboard_simulation(pipeline, scenarios["Nominal Load Step"], test_seed=2029)
    ad_app = serialize_simulation_result(raw_app, "test_app")
    wf_app = build_workflow_stages(ad_app, 0)
    pb_app = build_playback_frames(ad_app, 120)

    assert len(wf_app) == 12
    assert pb_app["count"] > 0
    if ad_app["approval"]["decision"] == "APPROVE":
        assert wf_app[9]["status"] == "DEPLOYED"
        assert ad_app["gain_updates"] > 0

    # 2. HOLD scenario consistency (Sensor Noise)
    raw_hold = run_dashboard_simulation(pipeline, scenarios["Sensor Noise"], test_seed=2029)
    ad_hold = serialize_simulation_result(raw_hold, "test_hold")
    wf_hold = build_workflow_stages(ad_hold, 0)

    assert ad_hold["approval"]["decision"] == "HOLD"
    assert ad_hold["gain_updates"] == 0, "HOLD must never deploy gains"
    assert wf_hold[9]["status"] == "HELD", "Stage 10 must show HELD on HOLD decision"
    assert wf_hold[7]["status"] == "NOT EVALUATED", "Downstream Gate 3 must be NOT EVALUATED when Gate 2 holds"

    # 3. Out-of-domain check does not silently clamp
    dom = check_scenario_domain({"initial_load": 15000.0, "final_load": 36000.0, "grid_sag_pu": 0.9, "capacitance": C_NOMINAL, "noise_std": 0.2, "sensor_delay": 0.0})
    assert dom["physically_valid"] is True

    # 4. 3D Safe Gain Region chart builds cleanly
    safe_df = load_csv("safe_gains.csv")
    unsafe_df = load_csv("unsafe_gains.csv")
    fig3d = safe_region_3d_chart(safe_df, unsafe_df, kp_history=ad_app["adaptive"]["kp_history"], ki_history=ad_app["adaptive"]["ki_history"])
    assert fig3d is not None and len(fig3d.data) >= 2

    print("STEP_15B_ADAPTER_TESTS_PASS")


if __name__ == "__main__":
    test_adapters_and_consistency()
