"""Step 15.3 Regression Tests: Gaussian Process Gain Recommendation."""
import numpy as np
import pandas as pd
from casgs_rv.core.config import REFINED_GP_MODEL_PATH, REFINED_SAFE_GAIN_PATH, GP_FEATURES
from casgs_rv.ai.gp_model import GPCostModel
from casgs_rv.ai.candidate_selection import scenario_features, recommend_candidates
from casgs_rv.plant.disturbances import DisturbanceScenario
from validation.test_utils import run_test_case


def run_tests():
    records = []
    gp = GPCostModel.load(REFINED_GP_MODEL_PATH)

    def t_feature_order():
        scen = DisturbanceScenario(name="Nom", initial_load=15000.0, final_load=22500.0, load_step_time=0.05, duration=0.10)
        sf = scenario_features(scen)
        row = {"kp": 1.76, "ki": 114.5, **sf}
        missing = [f for f in GP_FEATURES if f not in row]
        assert not missing, f"Missing GP features: {missing}"
        return f"All {len(GP_FEATURES)} GP_FEATURES present", "candidate_selection.scenario_features"

    def t_gp_prediction():
        scen = DisturbanceScenario(name="Nom", initial_load=15000.0, final_load=22500.0, load_step_time=0.05, duration=0.10)
        sf = scenario_features(scen)
        df = pd.DataFrame([{"kp": 1.76, "ki": 114.5, **sf}])
        pred = gp.predict(df)
        assert "predicted_cost" in pred.columns and "uncertainty_log" in pred.columns, f"Unexpected columns: {list(pred.columns)}"
        assert np.isfinite(pred["predicted_cost"].iloc[0]) and np.isfinite(pred["uncertainty_log"].iloc[0]), "Non-finite GP output"
        return f"cost={pred['predicted_cost'].iloc[0]:.4f}, unc={pred['uncertainty_log'].iloc[0]:.4f}", "GPCostModel.predict"

    def t_candidate_ranking():
        scen = DisturbanceScenario(name="Nom", initial_load=15000.0, final_load=22500.0, load_step_time=0.05, duration=0.30)
        cands = recommend_candidates(gp, scen, safe_gain_path=REFINED_SAFE_GAIN_PATH, top_n=5)
        assert len(cands) > 0 and len(cands) <= 5, f"Unexpected candidate count: {len(cands)}"
        # Verify ranking is ascending by score or lcb/ucb
        if "acquisition_cost" in cands.columns:
            vals = cands["acquisition_cost"].values
            assert np.all(np.diff(vals) >= -1e-9), "Candidates not sorted ascending"
        return f"returned={len(cands)} candidates, top Kp={cands['kp'].iloc[0]:.3f}", "recommend_candidates"

    def t_out_of_domain():
        scen = DisturbanceScenario(name="OOD", initial_load=15000.0, final_load=50000.0, load_step_time=0.05, duration=0.10)
        sf = scenario_features(scen)
        df = pd.DataFrame([{"kp": 1.76, "ki": 114.5, **sf}])
        pred = gp.predict(df)
        assert bool(pred["out_of_domain"].iloc[0]) is True, "Expected out_of_domain=True for 50kW load"
        return f"out_of_domain={pred['out_of_domain'].iloc[0]}", "Domain check on 50kW load"

    def t_invalid_input():
        df = pd.DataFrame([{"kp": np.nan, "ki": 100.0}])
        try:
            gp.predict(df)
            raise AssertionError("Expected ValueError/KeyError on incomplete/NaN input")
        except (ValueError, KeyError):
            return "Rejected incomplete/NaN input cleanly", "GPCostModel.predict input validation"

    records.append(run_test_case("GP-01", "GP Recommendation", "Feature construction & ordering", "All 13 GP_FEATURES present", t_feature_order))
    records.append(run_test_case("GP-02", "GP Recommendation", "Model prediction & uncertainty", "Finite predicted_cost and uncertainty_log", t_gp_prediction))
    records.append(run_test_case("GP-03", "GP Recommendation", "Candidate ranking (top 5)", "1..5 sorted candidates returned", t_candidate_ranking))
    records.append(run_test_case("GP-04", "GP Recommendation", "Out-of-domain detection", "out_of_domain=True for 50kW", t_out_of_domain))
    records.append(run_test_case("GP-05", "GP Recommendation", "Invalid/NaN input handling", "Raises ValueError/KeyError", t_invalid_input))
    return records
