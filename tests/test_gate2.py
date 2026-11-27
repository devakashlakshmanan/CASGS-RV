
from pathlib import Path
from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    GP_MODEL_PATH,
    GATE2_CERTAINTY_THRESHOLD
)

from casgs_rv.verification.gate1 import (
    SafeGainGate,
    Gate1Result
)

from casgs_rv.verification.gate2 import (
    CertaintyGate,
    log_gate2_decision
)

from casgs_rv.estimation.sensor_health import SensorStatus

from casgs_rv.ai.gp_model import GPCostModel

from casgs_rv.ai.candidate_selection import (
    recommend_candidates,
    scenario_features
)

from casgs_rv.plant.disturbances import get_scenarios


def print_result(name, result):

    print("\n" + "-" * 55)

    print("Test:", name)

    print(
        f"GP certainty: "
        f"{result.gp_certainty:.4f}"
    )

    print(
        f"Region certainty: "
        f"{result.region_certainty:.4f}"
    )

    print(
        f"Sensor certainty: "
        f"{result.sensor_certainty:.4f}"
    )

    print(
        f"Overall certainty: "
        f"{result.overall_certainty:.4f}"
    )

    print(
        "Limiting factor:",
        result.limiting_factor
    )

    print(
        "Decision:",
        result.decision
    )

    print(
        "Reason:",
        result.reason
    )

    print(
        f"Latency: "
        f"{result.latency_ms:.4f} ms"
    )


def main():

    output_dir = Path("results")

    output_dir.mkdir(exist_ok=True)

    gate2 = CertaintyGate()

    print("=" * 65)

    print("CASGS-RV - Gate 2 Certainty Verification")

    print("=" * 65)

    print(
        "Certainty threshold:",
        gate2.threshold
    )

    # ======================================
    # SYNTHETIC FUNCTIONAL TEST INPUTS
    # These are not real verified gains.
    # ======================================

    synthetic_gate1 = Gate1Result(

        decision="ACCEPT",

        passed=True,

        proposed_kp=1.0,

        proposed_ki=250.0,

        verified_kp=1.0,

        verified_ki=250.0,

        projection_distance=0.0,

        unsafe_distance=0.10,

        reason="Synthetic unit test only."

    )

    healthy_sensor = SensorStatus(

        measured_voltage=V_REF,

        noise_std=0.1,

        delay_s=0.0001,

        sample_age_s=0.0001,

        residual_v=0.5,

        data_available=True

    )

    test_records = []

    def run_test(
        name,
        gate1_result,
        uncertainty,
        sensor,
        expected,
        out_of_domain=False
    ):

        result = gate2.verify(

            gate1_result=gate1_result,

            uncertainty_log=uncertainty,

            sensor_status=sensor,

            out_of_domain=out_of_domain

        )

        print_result(
            name,
            result
        )

        assert result.decision == expected, (

            f"{name}: Expected {expected}, "

            f"received {result.decision}"

        )

        assert 0.0 <= result.overall_certainty <= 1.0

        test_records.append({

            "test": name,

            "test_type": "synthetic",

            **asdict(result)

        })

        log_gate2_decision(

            result,

            scenario=f"SYNTHETIC: {name}"

        )

    # ======================================
    # Test 1: All conditions healthy
    # ======================================

    run_test(

        "Healthy operating conditions",

        synthetic_gate1,

        0.05,

        healthy_sensor,

        expected="PASS"

    )

    # ======================================
    # Test 2: High GP uncertainty
    # ======================================

    run_test(

        "High GP uncertainty",

        synthetic_gate1,

        0.80,

        healthy_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 3: Near rejected gain
    # ======================================

    near_unsafe = replace(

        synthetic_gate1,

        unsafe_distance=0.01

    )

    run_test(

        "Near rejected gain",

        near_unsafe,

        0.05,

        healthy_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 4: Excessive sensor noise
    # ======================================

    noisy_sensor = replace(

        healthy_sensor,

        noise_std=1.5

    )

    run_test(

        "Excessive sensor noise",

        synthetic_gate1,

        0.05,

        noisy_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 5: Excessive sensor delay
    # ======================================

    delayed_sensor = replace(

        healthy_sensor,

        delay_s=0.004

    )

    run_test(

        "Excessive sensor delay",

        synthetic_gate1,

        0.05,

        delayed_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 6: Stale sensor data
    # ======================================

    stale_sensor = replace(

        healthy_sensor,

        sample_age_s=0.010

    )

    run_test(

        "Stale sensor measurement",

        synthetic_gate1,

        0.05,

        stale_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 7: Missing sensor data
    # ======================================

    missing_sensor = replace(

        healthy_sensor,

        data_available=False

    )

    run_test(

        "Sensor data unavailable",

        synthetic_gate1,

        0.05,

        missing_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 8: Invalid sensor measurement
    # ======================================

    invalid_sensor = replace(

        healthy_sensor,

        measured_voltage=np.nan

    )

    run_test(

        "Invalid sensor measurement",

        synthetic_gate1,

        0.05,

        invalid_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 9: Inconsistent measurement
    # ======================================

    inconsistent_sensor = replace(

        healthy_sensor,

        residual_v=8.0

    )

    run_test(

        "Inconsistent sensor measurement",

        synthetic_gate1,

        0.05,

        inconsistent_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 10: Gate 1 rejected
    # ======================================

    rejected_gate1 = replace(

        synthetic_gate1,

        decision="REJECT",

        passed=False,

        verified_kp=None,

        verified_ki=None

    )

    run_test(

        "Gate 1 rejection",

        rejected_gate1,

        0.05,

        healthy_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 11: Outside training domain
    # ======================================

    run_test(

        "Outside GP training domain",

        synthetic_gate1,

        0.05,

        healthy_sensor,

        expected="HOLD",

        out_of_domain=True

    )

    # ======================================
    # Test 12: Missing region information
    # ======================================

    missing_region = replace(

        synthetic_gate1,

        unsafe_distance=None

    )

    run_test(

        "Missing rejected gain information",

        missing_region,

        0.05,

        healthy_sensor,

        expected="HOLD"

    )

    # ======================================
    # Test 13: Invalid GP uncertainty
    # ======================================

    run_test(

        "Invalid GP uncertainty",

        synthetic_gate1,

        np.nan,

        healthy_sensor,

        expected="HOLD"

    )

    # ======================================
    # AI + GATE 1 + GATE 2 INTEGRATION
    # ======================================

    print("\n" + "=" * 65)

    print("AI + GATE 1 + GATE 2 INTEGRATION")

    print("=" * 65)

    gate1 = SafeGainGate()

    ai_records = []

    if (

        Path(GP_MODEL_PATH).exists()

        and gate1.ready

    ):

        gp = GPCostModel.load(
            GP_MODEL_PATH
        )

        for scenario in get_scenarios():

            print(
                f"\nScenario: {scenario.name}"
            )

            candidates = recommend_candidates(

                gp_model=gp,

                scenario=scenario

            )

            if candidates.empty:

                print(
                    "HOLD: No admissible candidates."
                )

                ai_records.append({

                    "scenario": scenario.name,

                    "decision": "HOLD",

                    "passed": False,

                    "reason": "No admissible candidates."

                })

                continue

            # Simulated diagnostic inputs.
            # Noise and delay come from scenario.
            # Other diagnostics are assumed healthy
            # for this isolated integration test.

            sensor = SensorStatus(

                measured_voltage=V_REF,

                noise_std=scenario.noise_std,

                delay_s=scenario.sensor_delay,

                sample_age_s=0.0001,

                residual_v=0.5,

                data_available=True

            )

            for row in candidates.itertuples(
                index=False
            ):

                # Independent Gate 1 check
                result1 = gate1.verify(

                    row.kp,

                    row.ki

                )

                uncertainty = row.uncertainty_log

                out_of_domain = bool(
                    row.out_of_domain
                )

                # Recompute prediction for the
                # exact verified gain pair.
                if result1.passed:

                    features = scenario_features(
                        scenario
                    )

                    features.update({

                        "kp": result1.verified_kp,

                        "ki": result1.verified_ki

                    })

                    prediction = gp.predict(
                        features
                    ).iloc[0]

                    uncertainty = float(

                        prediction["uncertainty_log"]

                    )

                    out_of_domain = bool(

                        prediction["out_of_domain"]

                    )

                # Gate 2 certainty verification
                result2 = gate2.verify(

                    gate1_result=result1,

                    uncertainty_log=uncertainty,

                    sensor_status=sensor,

                    out_of_domain=out_of_domain

                )

                print_result(

                    f"{scenario.name} - Rank {row.rank}",

                    result2

                )

                log_gate2_decision(

                    result2,

                    scenario=scenario.name

                )

                ai_records.append({

                    "scenario": scenario.name,

                    "rank": row.rank,

                    "gate1_decision": result1.decision,

                    "uncertainty_log": uncertainty,

                    "diagnostics": "simulated",

                    **asdict(result2)

                })

    else:

        print(

            "HOLD: Model or safety "

            "reference unavailable."

        )

        ai_records.append({

            "scenario": "All",

            "decision": "HOLD",

            "passed": False,

            "reason": "Model or reference unavailable."

        })

    # ======================================
    # Save results
    # ======================================

    test_df = pd.DataFrame(
        test_records
    )

    ai_df = pd.DataFrame(
        ai_records
    )

    test_df.to_csv(

        output_dir / "gate2_test_results.csv",

        index=False

    )

    ai_df.to_csv(

        output_dir / "gate2_ai_results.csv",

        index=False

    )

    # ======================================
    # Print summary
    # ======================================

    print("\n" + "=" * 65)

    print("GATE 2 SUMMARY")

    print("=" * 65)

    print(
        "\nSynthetic functional tests:"
    )

    print(
        test_df["decision"].value_counts()
    )

    print(
        "\nActual model integration decisions:"
    )

    print(
        ai_df["decision"].value_counts()
    )

    print(

        f"\nMean verification latency: "

        f"{test_df['latency_ms'].mean():.4f} ms"

    )

    # ======================================
    # Graph 1: Certainty scores
    # ======================================

    fig1, ax1 = plt.subplots(
        figsize=(15, 7)
    )

    x = np.arange(
        len(test_df)
    )

    width = 0.20

    ax1.bar(

        x - 1.5 * width,

        test_df["gp_certainty"],

        width,

        label="GP certainty"

    )

    ax1.bar(

        x - 0.5 * width,

        test_df["region_certainty"],

        width,

        label="Region certainty"

    )

    ax1.bar(

        x + 0.5 * width,

        test_df["sensor_certainty"],

        width,

        label="Sensor certainty"

    )

    ax1.bar(

        x + 1.5 * width,

        test_df["overall_certainty"],

        width,

        label="Overall certainty"

    )

    ax1.axhline(

        GATE2_CERTAINTY_THRESHOLD,

        color="red",

        linestyle="--",

        label="Certainty threshold"

    )

    ax1.set_xticks(x)

    ax1.set_xticklabels(

        test_df["test"],

        rotation=45,

        ha="right"

    )

    ax1.set_ylim(0, 1.10)

    ax1.set_ylabel("Certainty score")

    ax1.set_title(

        "CASGS-RV - Synthetic Certainty Tests"

    )

    ax1.legend()

    ax1.grid(
        True,
        axis="y",
        alpha=0.3
    )

    fig1.tight_layout()

    fig1.savefig(

        output_dir / "gate2_certainty_scores.png",

        dpi=150

    )

    # ======================================
    # Graph 2: Overall certainty
    # ======================================

    fig2, ax2 = plt.subplots(
        figsize=(12, 8)
    )

    colors = [

        "green" if decision == "PASS"

        else "red"

        for decision in test_df["decision"]

    ]

    ax2.barh(

        test_df["test"],

        test_df["overall_certainty"],

        color=colors

    )

    ax2.axvline(

        GATE2_CERTAINTY_THRESHOLD,

        color="black",

        linestyle="--",

        label="Required certainty"

    )

    ax2.set_xlim(0, 1.05)

    ax2.set_xlabel(
        "Overall certainty"
    )

    ax2.set_title(

        "Gate 2 - PASS / HOLD Functional Tests"

    )

    ax2.legend()

    ax2.grid(
        True,
        axis="x",
        alpha=0.3
    )

    fig2.tight_layout()

    fig2.savefig(

        output_dir / "gate2_decisions.png",

        dpi=150

    )

    print(
        "\nAll functional assertions passed."
    )

    print(
        "Gate 2 test completed."
    )

    plt.show()


if __name__ == "__main__":

    main()
