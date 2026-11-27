"""Step 15.3 Regression Tests: RLS Capacitance Estimation & Independent Validation."""
from casgs_rv.core.config import C_NOMINAL, RLS_C_MIN, RLS_C_MAX, STARTUP_KP, STARTUP_KI
from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.simulation import simulate
from casgs_rv.estimation.noise_robust_rls import estimate_from_measurements
from casgs_rv.estimation.independent_validation import validate_capacitance
from validation.test_utils import run_test_case


def run_tests():
    records = []

    def t_rls_nominal():
        scen = DisturbanceScenario(name="RLS Nom", initial_load=15000.0, final_load=25000.0, load_step_time=0.03, duration=0.10, noise_std=0.2, seed=42)
        res = simulate(kp=STARTUP_KP, ki=STARTUP_KI, scenario=scen)
        rls_obj, hist_df, age_s = estimate_from_measurements(res, sensor_delay_s=0.0)
        c_hat = rls_obj.theta * rls_obj.c_scale
        assert RLS_C_MIN <= c_hat <= RLS_C_MAX, f"c_hat out of bounds: {c_hat}"
        rel_err = abs(c_hat - C_NOMINAL) / C_NOMINAL
        assert rel_err < 0.15, f"Relative error too high: {rel_err:.3f}"
        return f"c_hat={c_hat*1000:.3f} mF, converged={rls_obj.converged}, age={age_s:.4f} s", "noise_robust_rls"

    def t_rls_insufficient_excitation():
        # Constant load, no step, zero noise -> insufficient excitation
        scen = DisturbanceScenario(name="Flat", initial_load=15000.0, final_load=15000.0, load_step_time=0.05, duration=0.10, noise_std=0.0, seed=42)
        res = simulate(kp=STARTUP_KP, ki=STARTUP_KI, scenario=scen)
        rls_obj, hist_df, age_s = estimate_from_measurements(res, sensor_delay_s=0.0)
        assert not rls_obj.converged, "Expected unconverged RLS under zero excitation"
        return f"converged={rls_obj.converged}, updates={rls_obj.update_count}", "Zero-excitation RLS check"

    def t_indep_validation_pass():
        scen = DisturbanceScenario(
            name="IV Pass",
            initial_load=15000.0,
            final_load=25000.0,
            load_step_time=0.05,
            grid_sag_pu=0.90,
            grid_sag_start=0.15,
            grid_sag_duration=0.05,
            duration=0.30,
            noise_std=0.2,
            seed=2026,
        )
        res = simulate(kp=STARTUP_KP, ki=STARTUP_KI, scenario=scen)
        rls_obj, _, _ = estimate_from_measurements(res, sensor_delay_s=0.0)
        c_hat = rls_obj.theta * rls_obj.c_scale
        iv = validate_capacitance(res, c_hat, sensor_delay_s=0.0)
        assert iv.passed, f"Expected independent validation PASS, got: {iv.reason}"
        return f"passed={iv.passed}, residual={iv.normalized_residual:.5f}", "independent_validation.validate_capacitance"

    def t_indep_validation_reject_wrong_c():
        scen = DisturbanceScenario(name="IV Reject", initial_load=15000.0, final_load=25000.0, load_step_time=0.03, duration=0.10, noise_std=0.2, seed=2026)
        res = simulate(kp=STARTUP_KP, ki=STARTUP_KI, scenario=scen)
        wrong_c = 0.005  # 2.5x nominal capacitance
        iv = validate_capacitance(res, wrong_c, sensor_delay_s=0.0)
        assert not iv.passed, f"Expected rejection for wrong capacitance 5mF, got PASS (residual={iv.normalized_residual:.5f})"
        return f"passed={iv.passed}, residual={iv.normalized_residual:.5f}", "Wrong capacitance rejection"

    records.append(run_test_case("RLS-01", "Estimation/IV", "Nominal RLS capacitance estimation", "c_hat within 15% of 2.0 mF", t_rls_nominal))
    records.append(run_test_case("RLS-02", "Estimation/IV", "Insufficient excitation rejection", "converged=False", t_rls_insufficient_excitation))
    records.append(run_test_case("RLS-03", "Estimation/IV", "Independent validation pass on accurate C_hat", "passed=True", t_indep_validation_pass))
    records.append(run_test_case("RLS-04", "Estimation/IV", "Independent validation reject inaccurate C_hat", "passed=False", t_indep_validation_reject_wrong_c))
    return records
