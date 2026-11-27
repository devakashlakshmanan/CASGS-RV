
from pathlib import Path
from dataclasses import asdict

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    C_NOMINAL,
    STARTUP_KP,
    STARTUP_KI,
    RLS_MAX_ESTIMATE_AGE_S,
    RLS_TEST_ERROR_LIMIT,
    RLS_INDEPENDENT_SEEDS,
    RLS_INDEPENDENT_OUTPUT_DIR
)

from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.simulation import simulate

from casgs_rv.estimation.noise_robust_rls import (
    estimate_from_measurements
)

from casgs_rv.estimation.independent_validation import (
    validate_capacitance
)


OUTPUT_DIR = Path(
    RLS_INDEPENDENT_OUTPUT_DIR
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def run_simulation(scenario):

    return simulate(

        kp=STARTUP_KP,

        ki=STARTUP_KI,

        scenario=scenario

    )


def main():

    print("=" * 65)

    print("CASGS-RV INDEPENDENT RLS VALIDATION")

    print("=" * 65)

    records = []

    negative_records = []

    test_id = 0

    for factor in [0.7, 1.0, 1.3]:

        for noise in [0.0, 0.5]:

            for delay in [0.0, 0.001]:

                for seed in RLS_INDEPENDENT_SEEDS:

                    if (
                        noise == 0
                        and seed
                        != RLS_INDEPENDENT_SEEDS[0]
                    ):

                        continue

                    test_id += 1

                    actual_c = (
                        factor * C_NOMINAL
                    )

                    identification = (
                        DisturbanceScenario(

                            name="Identification",

                            initial_load=6000,

                            final_load=18000,

                            load_step_time=0.05,

                            load_ramp_time=0.001,

                            capacitance=actual_c,

                            noise_std=noise,

                            sensor_delay=delay,

                            seed=seed,

                            duration=0.30

                        )
                    )

                    validation = (
                        DisturbanceScenario(

                            name="Independent Validation",

                            initial_load=18000,

                            final_load=6000,

                            load_step_time=0.05,

                            load_ramp_time=0.001,

                            capacitance=actual_c,

                            noise_std=noise,

                            sensor_delay=delay,

                            seed=seed + 1000,

                            duration=0.30

                        )
                    )

                    identification_result = (
                        run_simulation(
                            identification
                        )
                    )

                    estimator, _, age = (
                        estimate_from_measurements(

                            identification_result,

                            sensor_delay_s=delay

                        )
                    )

                    estimated_c = (
                        estimator.capacitance
                    )

                    error_pct = (

                        abs(
                            estimated_c - actual_c
                        )

                        / actual_c * 100

                    )

                    validation_result = (
                        run_simulation(
                            validation
                        )
                    )

                    check = validate_capacitance(

                        validation_result,

                        estimated_c,

                        sensor_delay_s=delay

                    )

                    identification_passed = bool(

                        estimator.converged

                        and not identification_result[
                            "tripped"
                        ]

                        and age
                        <= RLS_MAX_ESTIMATE_AGE_S

                    )

                    # Include the elapsed validation
                    # interval in the estimate age.

                    total_age = (
                        age
                        + validation_result["time"][-1]
                    )

                    fresh = bool(
                        total_age
                        <= RLS_MAX_ESTIMATE_AGE_S
                    )

                    eligible = bool(

                        identification_passed

                        and check.passed

                        and fresh

                    )

                    accurate = bool(

                        error_pct
                        <= RLS_TEST_ERROR_LIMIT * 100

                    )

                    records.append({

                        "test_id": test_id,

                        "actual_capacitance_mf":
                            actual_c * 1000,

                        "estimated_capacitance_mf":
                            estimated_c * 1000,

                        "noise_std_v": noise,

                        "sensor_delay_s": delay,

                        "seed": seed,

                        "error_pct": error_pct,

                        "rls_converged":
                            estimator.converged,

                        "identification_passed":
                            identification_passed,

                        "estimate_age_s": age,

                        "total_estimate_age_s":
                            total_age,

                        "fresh_after_validation":
                            fresh,

                        "independent_passed":
                            check.passed,

                        "normalized_residual":
                            check.normalized_residual,

                        "informative_windows":
                            check.informative_windows,

                        "validation_reason":
                            check.reason,

                        "accurate": accurate,

                        "eligible_for_gate3":
                            eligible,

                        "decision":
                            "PASS" if eligible else "HOLD"

                    })

                    print(

                        f"Test {test_id}: "

                        f"C={actual_c * 1000:.2f} mF | "

                        f"Error={error_pct:.3f}% | "

                        f"RLS={estimator.converged} | "

                        f"Independent={check.decision} | "

                        f"Fresh={fresh}"

                    )

                    # Negative controls:
                    # deliberately incorrect estimates.
                    # True C is used only for testing.

                    for multiplier in [0.7, 1.3]:

                        wrong_c = (
                            actual_c * multiplier
                        )

                        negative = (
                            validate_capacitance(

                                validation_result,

                                wrong_c,

                                sensor_delay_s=delay

                            )
                        )

                        negative_records.append({

                            "test_id": test_id,

                            "test_type":
                                "Incorrect capacitance",

                            "actual_capacitance_f":
                                actual_c,

                            "injected_capacitance_f":
                                wrong_c,

                            **asdict(negative),

                            "test_passed":
                                not negative.passed

                        })

    # Insufficient-excitation negative control.

    steady = DisturbanceScenario(

        name="Steady State",

        initial_load=6000,

        final_load=6000,

        capacitance=C_NOMINAL,

        noise_std=0.5,

        seed=2026,

        duration=0.30

    )

    steady_result = run_simulation(
        steady
    )

    steady_check = validate_capacitance(

        steady_result,

        C_NOMINAL

    )

    negative_records.append({

        "test_id": 0,

        "test_type":
            "Insufficient excitation",

        **asdict(steady_check),

        "test_passed":
            not steady_check.passed

    })

    summary = pd.DataFrame(records)

    negatives = pd.DataFrame(
        negative_records
    )

    summary.to_csv(

        OUTPUT_DIR
        / "independent_validation_summary.csv",

        index=False

    )

    negatives.to_csv(

        OUTPUT_DIR
        / "independent_negative_tests.csv",

        index=False

    )

    print("\n" + "=" * 65)

    print("INDEPENDENT VALIDATION REPORT")

    print("=" * 65)

    print("Total tests:", len(summary))

    print(

        "RLS identification passed:",

        summary["identification_passed"].sum()

    )

    print(

        "Independent validation passed:",

        summary["independent_passed"].sum()

    )

    print(

        "Accurate estimates:",

        summary["accurate"].sum()

    )

    print(

        "Fresh after validation:",

        summary["fresh_after_validation"].sum()

    )

    print(

        "Eligible for Gate 3:",

        summary["eligible_for_gate3"].sum()

    )

    print(

        "Negative controls passed:",

        negatives["test_passed"].sum(),

        "/", len(negatives)

    )

    print(

        "\nIndependent capacitance validation completed."

    )


if __name__ == "__main__":

    main()
