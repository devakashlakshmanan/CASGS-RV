"""Step 15.3 Regression Tests: Integrated Autonomous Pipeline & End-to-End Execution."""
from casgs_rv.pipeline.autonomous_approval import AutonomousApprovalPipeline
from experiments.final_benchmark import get_final_scenarios
from casgs_rv.dashboard.utils import run_dashboard_simulation
from validation.test_utils import run_test_case


def run_tests():
    records = []
    scenarios = {s.name: (s, cat) for s, cat in get_final_scenarios()}
    pipeline = AutonomousApprovalPipeline()

    def t_e2e_approve_scenario():
        scen, _ = scenarios["Nominal Load Step"]
        res = run_dashboard_simulation(pipeline, scen, test_seed=2029)
        app = res["approval"]
        assert app["decision"] in {"APPROVE", "HOLD"}, f"Unexpected decision: {app['decision']}"
        if app["decision"] == "APPROVE":
            assert res["gain_updates"] > 0, "Approved scenario had 0 gain updates"
            assert not res["adaptive"]["tripped"], "Approved nominal scenario tripped"
        return (
            f"decision={app['decision']}, gain_updates={res['gain_updates']}, "
            f"iae_imp={res['iae_improvement_pct']:.2f}%, rt_eligible={res['real_time_eligible']}",
            "AutonomousApprovalPipeline + simulate_protected (Nominal Load Step)",
        )

    def t_e2e_hold_preserves_gains():
        # Pick a scenario that triggers HOLD (e.g., Sensor Noise or Combined Disturbances)
        scen_name = "Sensor Noise" if "Sensor Noise" in scenarios else list(scenarios.keys())[-1]
        scen, _ = scenarios[scen_name]
        res = run_dashboard_simulation(pipeline, scen, test_seed=2029)
        app = res["approval"]
        if app["decision"] != "APPROVE":
            assert res["gain_updates"] == 0, f"HOLD decision still performed {res['gain_updates']} gain updates!"
        return (
            f"scenario={scen_name}, decision={app['decision']}, stage={app.get('stage')}, gain_updates={res['gain_updates']}",
            f"HOLD gain preservation ({scen_name})",
        )

    records.append(run_test_case("E2E-01", "End-to-End", "Integrated Nominal Load Step pipeline", "Valid autonomous decision and protected simulation", t_e2e_approve_scenario))
    records.append(run_test_case("E2E-02", "End-to-End", "Upstream HOLD prevents gain deployment", "gain_updates == 0 when decision != APPROVE", t_e2e_hold_preserves_gains))
    return records
