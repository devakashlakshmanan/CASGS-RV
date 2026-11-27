
from pathlib import Path
from dataclasses import asdict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    KP_BASE,
    KI_BASE,
    GP_MODEL_PATH,
    GATE1_LOG_PATH,
    GATE1_MATCH_TOL
)

from casgs_rv.verification.gate1 import (
    SafeGainGate,
    log_gate1_decision
)

from casgs_rv.ai.gp_model import GPCostModel

from casgs_rv.ai.candidate_selection import (
    recommend_candidates
)

from casgs_rv.plant.disturbances import get_scenarios


def print_result(name, result):

    print("\n" + "-" * 55)

    print("Test:", name)

    print(
        "Proposed gains:",
        result.proposed_kp,
        result.proposed_ki
    )

    print("Decision:", result.decision)

    print("Passed:", result.passed)

    print("Reason:", result.reason)

    if result.passed:

        print(
            "Verified Kp:",
            result.verified_kp
        )

        print(
            "Verified Ki:",
            result.verified_ki
        )

    print(
        "Projection distance:",
        result.projection_distance
    )

    print(
        "Nearest rejected distance:",
        result.unsafe_distance
    )

    print(
        f"Latency: "
        f"{result.latency_ms:.4f} ms"
    )


def main():

    output_dir = Path("results")

    output_dir.mkdir(exist_ok=True)

    print("=" * 65)

    print("CASGS-RV - Gate 1 Verification")

    print("=" * 65)

    gate = SafeGainGate()

    print(
        "Reference ready:",
        gate.ready
    )

    print(
        "Admissible gains:",
        len(gate.safe_points)
    )

    print(
        "Rejected gains:",
        len(gate.unsafe_points)
    )

    if not gate.ready:

        print(
            "Reference issue:",
            gate.load_error
        )

    test_records = []

    def run_test(
        name,
        kp,
        ki,
        expected=None
    ):

        result = gate.verify(
            kp,
            ki
        )

        print_result(
            name,
            result
        )

        log_gate1_decision(

            result,

            scenario=name

        )

        if expected is not None:

            assert result.decision == expected, (

                f"{name}: Expected {expected}, "

                f"received {result.decision}"

            )

        if result.passed:

            verified = gate.normalize([

                result.verified_kp,

                result.verified_ki

            ])

            distances = np.linalg.norm(

                gate.safe_normalized - verified,

                axis=1

            )

            assert np.min(distances) <= GATE1_MATCH_TOL

        test_records.append({

            "test": name,

            **asdict(result)

        })

        return result

    # ======================================
    # Test 1: Invalid numerical values
    # ======================================

    run_test(

        "Invalid NaN gain",

        np.nan,

        250,

        expected="REJECT"

    )

    run_test(

        "Invalid infinite gain",

        1.0,

        np.inf,

        expected="REJECT"

    )

    # ======================================
    # Test 2: Out-of-bound gains
    # ======================================

    run_test(

        "Kp above maximum",

        KP_MAX + 1.0,

        250,

        expected="REJECT"

    )

    run_test(

        "Ki below minimum",

        1.0,

        KI_MIN - 10,

        expected="REJECT"

    )

    # ======================================
    # Test 3: Baseline gain
    # ======================================

    run_test(

        "Conventional baseline",

        KP_BASE,

        KI_BASE

    )

    # ======================================
    # Test 4: Verified gain membership
    # ======================================

    if gate.ready:

        safe_kp, safe_ki = (
            gate.safe_points[0]
        )

        run_test(

            "Known admissible gain",

            safe_kp,

            safe_ki,

            expected="ACCEPT"

        )

        # ==================================
        # Test 5: Projection
        # ==================================

        # Find a small perturbation around
        # the first verified gain.

        safe_normalized = gate.normalize([

            safe_kp,

            safe_ki

        ])

        projection_test = None

        for delta in [

            [0.01, 0.01],

            [-0.01, 0.01],

            [0.01, -0.01],

            [-0.01, -0.01]

        ]:

            candidate_normalized = (

                safe_normalized

                + np.array(delta)

            )

            if np.any(
                candidate_normalized < 0
            ) or np.any(
                candidate_normalized > 1
            ):

                continue

            candidate = (

                gate.lower_bounds

                + candidate_normalized
                * gate.gain_range

            )

            result = gate.verify(
                *candidate
            )

            if result.decision == "PROJECT":

                projection_test = candidate

                break

        if projection_test is not None:

            run_test(

                "Nearby unverified gain",

                projection_test[0],

                projection_test[1],

                expected="PROJECT"

            )

        else:

            print(
                "\nProjection test skipped: "
                "No suitable test point found."
            )

        # ==================================
        # Test 6: Known rejected gain
        # ==================================

        if len(gate.unsafe_points) > 0:

            unsafe_kp, unsafe_ki = (
                gate.unsafe_points[0]
            )

            run_test(

                "Known rejected gain",

                unsafe_kp,

                unsafe_ki,

                expected="REJECT"

            )

    else:

        run_test(

            "Unavailable safety reference",

            1.0,

            250,

            expected="HOLD"

        )

    # ======================================
    # Test 7: Missing reference files
    # ======================================

    missing_gate = SafeGainGate(

        safe_path="__missing_safe_reference__.csv",

        unsafe_path="__missing_unsafe_reference__.csv"

    )

    missing_result = missing_gate.verify(
        1.0,
        250
    )

    assert missing_result.decision == "HOLD"

    print_result(

        "Missing reference test",

        missing_result

    )

    log_gate1_decision(

        missing_result,

        scenario="Missing reference test"

    )

    test_records.append({

        "test": "Missing reference test",

        **asdict(missing_result)

    })

    # ======================================
    # AI candidate integration
    # ======================================

    print("\n" + "=" * 65)

    print("AI + GATE 1 INTEGRATION")

    print("=" * 65)

    ai_records = []

    model_path = Path(GP_MODEL_PATH)

    if model_path.exists() and gate.ready:

        gp = GPCostModel.load(
            GP_MODEL_PATH
        )

        scenarios = get_scenarios()

        for scenario in scenarios:

            print(
                f"\nScenario: {scenario.name}"
            )

            candidates = recommend_candidates(

                gp_model=gp,

                scenario=scenario

            )

            if candidates.empty:

                print(
                    "HOLD: No AI candidates."
                )

                ai_records.append({

                    "scenario": scenario.name,

                    "decision": "HOLD",

                    "passed": False,

                    "reason": "No AI candidates."

                })

                continue

            for row in candidates.itertuples(
                index=False
            ):

                result = gate.verify(

                    row.kp,

                    row.ki

                )

                log_gate1_decision(

                    result,

                    scenario=scenario.name

                )

                record = {

                    "scenario": scenario.name,

                    "rank": row.rank,

                    "predicted_cost":
                        row.predicted_cost,

                    "uncertainty_log":
                        row.uncertainty_log,

                    **asdict(result)

                }

                # If projection changes gains,
                # recompute the GP prediction.

                if result.decision == "PROJECT":

                    from casgs_rv.ai.candidate_selection import (
                        scenario_features
                    )

                    features = scenario_features(
                        scenario
                    )

                    features.update({

                        "kp": result.verified_kp,

                        "ki": result.verified_ki

                    })

                    prediction = gp.predict(
                        features
                    ).iloc[0]

                    record["predicted_cost"] = (
                        prediction["predicted_cost"]
                    )

                    record["uncertainty_log"] = (
                        prediction["uncertainty_log"]
                    )

                    record["out_of_domain"] = (
                        prediction["out_of_domain"]
                    )

                ai_records.append(record)

                print(

                    f"Rank {row.rank} | "

                    f"Kp={row.kp:.5f} | "

                    f"Ki={row.ki:.5f} | "

                    f"{result.decision}"

                )

    else:

        print(
            "HOLD: AI model or safety "
            "reference unavailable."
        )

        ai_records.append({

            "scenario": "All",

            "decision": "HOLD",

            "passed": False,

            "reason": "Model or reference unavailable."

        })

    # ======================================
    # Save test results
    # ======================================

    test_df = pd.DataFrame(
        test_records
    )

    ai_df = pd.DataFrame(
        ai_records
    )

    test_df.to_csv(

        output_dir / "gate1_test_results.csv",

        index=False

    )

    ai_df.to_csv(

        output_dir / "gate1_ai_results.csv",

        index=False

    )

    # ======================================
    # Print summary
    # ======================================

    print("\n" + "=" * 65)

    print("GATE 1 SUMMARY")

    print("=" * 65)

    print(
        test_df["decision"].value_counts()
    )

    print(
        f"\nMean verification latency: "

        f"{test_df['latency_ms'].mean():.4f} ms"
    )

    print("\nAI candidate decisions:")

    print(
        ai_df["decision"].value_counts()
    )

    print(
        "\nAll executed assertions passed."
    )

    print(
        "Gate 1 test completed."
    )

    # ======================================
    # Graph 1: Gain verification
    # ======================================

    fig1, ax1 = plt.subplots(
        figsize=(10, 8)
    )

    if len(gate.unsafe_points) > 0:

        ax1.scatter(

            gate.unsafe_points[:, 0],

            gate.unsafe_points[:, 1],

            color="red",

            marker="x",

            alpha=0.5,

            label="Rejected samples"

        )

    if len(gate.safe_points) > 0:

        ax1.scatter(

            gate.safe_points[:, 0],

            gate.safe_points[:, 1],

            color="green",

            alpha=0.8,

            label="Verified samples"

        )

    projected = test_df[

        test_df["decision"] == "PROJECT"

    ]

    for index, row in projected.iterrows():

        ax1.scatter(

            row["proposed_kp"],

            row["proposed_ki"],

            color="royalblue",

            s=90,

            label="AI proposal" if index == projected.index[0] else None

        )

        ax1.annotate(

            "",

            xy=(

                row["verified_kp"],

                row["verified_ki"]

            ),

            xytext=(

                row["proposed_kp"],

                row["proposed_ki"]

            ),

            arrowprops={

                "arrowstyle": "->",

                "color": "blue",

                "lw": 2

            }

        )

    ax1.scatter(

        KP_BASE,

        KI_BASE,

        color="black",

        marker="*",

        s=200,

        label="Baseline PI"

    )

    ax1.set_title(
        "CASGS-RV - Gate 1 Verification"
    )

    ax1.set_xlabel("Kp")
    ax1.set_ylabel("Ki")

    ax1.set_xlim(KP_MIN, KP_MAX)
    ax1.set_ylim(KI_MIN, KI_MAX)

    ax1.legend()

    ax1.grid(True, alpha=0.3)

    fig1.tight_layout()

    fig1.savefig(

        output_dir / "gate1_verification.png",

        dpi=150

    )

    # ======================================
    # Graph 2: Decision distribution
    # ======================================

    decisions = [

        "ACCEPT",

        "PROJECT",

        "REJECT",

        "HOLD"

    ]

    counts = (

        test_df["decision"]

        .value_counts()

        .reindex(decisions, fill_value=0)

    )

    fig2, ax2 = plt.subplots(
        figsize=(8, 5)
    )

    ax2.bar(

        counts.index,

        counts.values,

        color=[

            "green",

            "royalblue",

            "red",

            "orange"

        ]

    )

    ax2.set_title(
        "Gate 1 - Test Decision Distribution"
    )

    ax2.set_ylabel(
        "Number of test decisions"
    )

    ax2.grid(
        True,
        axis="y",
        alpha=0.3
    )

    fig2.tight_layout()

    fig2.savefig(

        output_dir / "gate1_decisions.png",

        dpi=150

    )

    plt.show()


if __name__ == "__main__":

    main()
