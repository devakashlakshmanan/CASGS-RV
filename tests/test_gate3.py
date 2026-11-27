
from pathlib import Path
from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    C_NOMINAL,
    KP_BASE,
    KI_BASE,
    GP_MODEL_PATH,
    RLS_WINDOW_S,
    REPLAY_MAX_CANDIDATES,
    REPLAY_MIN_IMPROVEMENT_PCT
)

from casgs_rv.plant.disturbances import (
    DisturbanceScenario,
    get_scenarios
)

from casgs_rv.simulation.simulation import simulate

from casgs_rv.estimation.rls_estimator import CapacitanceRLS

from casgs_rv.estimation.event_recorder import record_event

from casgs_rv.verification.gate1 import SafeGainGate

from casgs_rv.verification.gate2 import (
    CertaintyGate,
    Gate2Result
)

from casgs_rv.estimation.sensor_health import SensorStatus

from casgs_rv.ai.gp_model import GPCostModel

from casgs_rv.ai.candidate_selection import (
    recommend_candidates,
    scenario_features
)

from casgs_rv.verification.gate3 import (
    ReplayVerificationGate,
    log_gate3_decision
)


def estimate_capacitance(event):

    estimator = CapacitanceRLS()

    window_steps = max(

        2,

        int(round(RLS_WINDOW_S / event.dt))

    )

    last_update_time = None

    # Synchronize delayed voltage with
    # corresponding current and load samples.

    delay_steps = int(round(

        event.scenario.sensor_delay / event.dt

    ))

    for end in range(

        window_steps + delay_steps,

        len(event.time),

        window_steps

    ):

        start = end - window_steps

        voltage_slice = slice(
            start, end + 1
        )

        aligned_slice = slice(

            start - delay_steps,

            end - delay_steps + 1

        )

        result = estimator.update(

            time=event.time[aligned_slice],

            voltage=event.measured_voltage[
                voltage_slice
            ],

            current=event.current[
                aligned_slice
            ],

            load_power=event.load[
                aligned_slice
            ]

        )

        if result.updated:

            last_update_time = event.time[
                end - delay_steps
            ]

    age = (

        float(event.time[-1] - last_update_time)

        if last_update_time is not None

        else None

    )

    return estimator, age


def print_result(name, result):

    print("\n" + "-" * 55)

    print("Test:", name)

    print("Decision:", result.decision)

    print("Reason:", result.reason)

    print("Twin RMSE:", result.twin_rmse_v)

    print("Twin max error:", result.twin_max_error_v)

    print(

        "Replay cases passed:",

        result.passed_cases,

        "/",

        result.total_cases

    )

    print(

        "Worst improvement (%):",

        result.worst_improvement_pct

    )

    print(

        f"Latency: {result.latency_ms:.3f} ms"

    )


def main():

    output_dir = Path("results")

    output_dir.mkdir(exist_ok=True)

    gate3 = ReplayVerificationGate()

    test_records = []

    replay_records = []

    ai_records = []

    plot_examples = []

    print("=" * 65)

    print("CASGS-RV - Gate 3 Replay Verification")

    print("=" * 65)

    # ======================================
    # SYNTHETIC FUNCTIONAL TESTS
    # ======================================

    test_scenario = DisturbanceScenario(

        name="Synthetic Functional Event",

        initial_load=3000,

        final_load=6000,

        capacitance=C_NOMINAL,

        noise_std=0.0,

        duration=0.30

    )

    plant_result = simulate(

        kp=KP_BASE,

        ki=KI_BASE,

        scenario=test_scenario

    )

    event = record_event(
        plant_result
    )

    # Synthetic Gate 2 result for isolated
    # functional testing only.

    synthetic_gate2 = Gate2Result(

        decision="PASS",

        passed=True,

        kp=KP_BASE,

        ki=KI_BASE,

        gp_certainty=1.0,

        region_certainty=1.0,

        sensor_certainty=1.0,

        overall_certainty=1.0,

        reason="Synthetic functional test only."

    )

    def run_test(

        name,

        test_event,

        gate2_result,

        capacitance,

        converged,

        age,

        expected

    ):

        result = gate3.verify(

            event=test_event,

            gate2_result=gate2_result,

            estimated_capacitance=capacitance,

            rls_converged=converged,

            estimate_age_s=age

        )

        print_result(
            name, result
        )

        assert result.decision == expected, (

            f"{name}: Expected {expected}, "

            f"received {result.decision}"

        )

        test_records.append({

            "test": name,

            "test_type": "synthetic",

            **asdict(result)

        })

        log_gate3_decision(

            result,

            scenario=f"SYNTHETIC: {name}"

        )

        return result

    # Test 1: Gate 2 rejection

    rejected_gate2 = replace(

        synthetic_gate2,

        decision="HOLD",

        passed=False

    )

    run_test(

        "Gate 2 rejection",

        event,

        rejected_gate2,

        C_NOMINAL,

        True,

        0.01,

        "HOLD"

    )

    # Test 2: RLS not converged

    run_test(

        "Unconfirmed capacitance estimate",

        event,

        synthetic_gate2,

        C_NOMINAL,

        False,

        0.01,

        "HOLD"

    )

    # Test 3: Stale RLS estimate

    run_test(

        "Stale capacitance estimate",

        event,

        synthetic_gate2,

        C_NOMINAL,

        True,

        1.0,

        "HOLD"

    )

    # Test 4: Incomplete recorded event

    incomplete_event = replace(

        event,

        complete=False

    )

    run_test(

        "Incomplete recorded event",

        incomplete_event,

        synthetic_gate2,

        C_NOMINAL,

        True,

        0.01,

        "HOLD"

    )

    # Test 5: Deliberate twin mismatch

    mismatched_event = replace(

        event,

        measured_voltage=(

            event.measured_voltage + 20.0

        )

    )

    mismatch_result = run_test(

        "Digital twin mismatch",

        mismatched_event,

        synthetic_gate2,

        C_NOMINAL,

        True,

        0.01,

        "HOLD"

    )

    assert (

        mismatch_result.reason

        == "Digital twin trust verification failed."

    )

    # Test 6: Identical gains cannot
    # demonstrate performance improvement.

    identical_result = run_test(

        "Identical candidate gains",

        event,

        synthetic_gate2,

        C_NOMINAL,

        True,

        0.01,

        "HOLD"

    )

    assert identical_result.total_cases == 9

    assert identical_result.passed_cases == 0

    assert identical_result.twin_rmse_v < 1e-6

    # ======================================
    # ACTUAL AI INTEGRATION
    # ======================================

    print("\n" + "=" * 65)

    print("AI + GATE 1 + GATE 2 + GATE 3")

    print("=" * 65)

    gate1 = SafeGainGate()

    gate2 = CertaintyGate()

    if (

        Path(GP_MODEL_PATH).exists()

        and gate1.ready

    ):

        gp = GPCostModel.load(
            GP_MODEL_PATH
        )

        for scenario in get_scenarios():

            print("\nScenario:", scenario.name)

            # Simulate the actual plant
            # using the existing controller.

            plant_result = simulate(

                kp=KP_BASE,

                ki=KI_BASE,

                scenario=scenario

            )

            event = record_event(
                plant_result
            )

            if not event.complete:

                ai_records.append({

                    "scenario": scenario.name,

                    "decision": "HOLD",

                    "reason":
                        "Recorded plant event incomplete."

                })

                continue

            # Estimate capacitance from
            # recorded measurement data.

            estimator, estimate_age = (

                estimate_capacitance(event)

            )

            print(

                f"Estimated C: "

                f"{estimator.capacitance * 1000:.4f} mF"

            )

            print(

                "RLS converged:",

                estimator.converged

            )

            if not estimator.converged:

                ai_records.append({

                    "scenario": scenario.name,

                    "decision": "HOLD",

                    "reason":
                        "RLS estimate not converged."

                })

                continue

            # AI receives estimated capacitance,
            # not the hidden actual plant value.

            estimated_scenario = replace(

                scenario,

                capacitance=estimator.capacitance

            )

            candidates = recommend_candidates(

                gp_model=gp,

                scenario=estimated_scenario,

                top_n=REPLAY_MAX_CANDIDATES

            )

            if candidates.empty:

                ai_records.append({

                    "scenario": scenario.name,

                    "decision": "HOLD",

                    "reason":
                        "No admissible AI candidates."

                })

                continue

            # Simulated sensor diagnostics.
            # Noise and delay are known
            # scenario parameters at this stage.

            sensor = SensorStatus(

                measured_voltage=float(

                    event.measured_voltage[-1]

                ),

                noise_std=scenario.noise_std,

                delay_s=scenario.sensor_delay,

                sample_age_s=0.0001,

                residual_v=0.5,

                data_available=True

            )

            for row in candidates.itertuples(
                index=False
            ):

                # Gate 1
                result1 = gate1.verify(

                    row.kp,

                    row.ki

                )

                uncertainty = float(
                    row.uncertainty_log
                )

                out_of_domain = bool(
                    row.out_of_domain
                )

                # Recompute GP prediction for
                # the exact verified gain pair.

                if result1.passed:

                    features = scenario_features(

                        estimated_scenario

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

                # Gate 2
                result2 = gate2.verify(

                    gate1_result=result1,

                    uncertainty_log=uncertainty,

                    sensor_status=sensor,

                    out_of_domain=out_of_domain

                )

                # Gate 3
                result3 = gate3.verify(

                    event=event,

                    gate2_result=result2,

                    estimated_capacitance=(
                        estimator.capacitance
                    ),

                    rls_converged=(
                        estimator.converged
                    ),

                    estimate_age_s=estimate_age

                )

                print_result(

                    f"{scenario.name} Rank {row.rank}",

                    result3

                )

                log_gate3_decision(

                    result3,

                    scenario=scenario.name

                )

                ai_records.append({

                    "scenario": scenario.name,

                    "rank": row.rank,

                    "gate1_decision":
                        result1.decision,

                    "gate2_decision":
                        result2.decision,

                    "overall_certainty":
                        result2.overall_certainty,

                    "rls_estimate_age_s":
                        estimate_age,

                    **asdict(result3)

                })

                for record in gate3.last_replay_records:

                    replay_records.append({

                        "scenario": scenario.name,

                        "rank": row.rank,

                        "kp": result3.kp,

                        "ki": result3.ki,

                        **record

                    })

                if gate3.last_trust_replay is not None:

                    plot_examples.append({

                        "scenario": scenario.name,

                        "event": event,

                        "trust":
                            gate3.last_trust_replay,

                        "candidate":
                            gate3.last_candidate_replay,

                        "decision":
                            result3.decision

                    })

                # Stop at the first approved
                # candidate for this scenario.

                if result3.passed:

                    break

    else:

        ai_records.append({

            "scenario": "All",

            "decision": "HOLD",

            "reason":
                "GP model or safe gain reference unavailable."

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

    replay_df = pd.DataFrame(
        replay_records
    )

    test_df.to_csv(

        output_dir / "gate3_test_results.csv",

        index=False

    )

    ai_df.to_csv(

        output_dir / "gate3_ai_results.csv",

        index=False

    )

    if replay_df.empty:

        replay_df = pd.DataFrame(columns=[

            "scenario",

            "rank",

            "kp",

            "ki",

            "capacitance_factor",

            "seed",

            "improvement_pct",

            "passed"

        ])

    replay_df.to_csv(

        output_dir / "gate3_replay_cases.csv",

        index=False

    )

    # ======================================
    # Graph 1: Digital twin trust comparison
    # ======================================

    fig1, ax1 = plt.subplots(
        figsize=(11, 6)
    )

    if plot_examples:

        example = next(

            (

                item for item in plot_examples

                if item["decision"] == "APPROVE"

            ),

            plot_examples[0]

        )

        recorded = example["event"]

        twin = example["trust"]

        ax1.plot(

            recorded.time * 1000,

            recorded.measured_voltage,

            label="Recorded plant voltage"

        )

        ax1.plot(

            twin["time"] * 1000,

            twin["measured_voltage"],

            "--",

            label="Digital twin replay"

        )

        ax1.set_title(

            "Twin Trust Verification - "

            + example["scenario"]

        )

        ax1.legend()

    else:

        ax1.text(

            0.5, 0.5,

            "No eligible actual twin replay",

            ha="center",

            va="center",

            transform=ax1.transAxes

        )

        ax1.set_title(
            "Digital Twin Trust Verification"
        )

    ax1.set_xlabel("Time (ms)")

    ax1.set_ylabel("DC-link voltage (V)")

    ax1.grid(True, alpha=0.3)

    fig1.tight_layout()

    fig1.savefig(

        output_dir / "gate3_twin_trust.png",

        dpi=150

    )

    # ======================================
    # Graph 2: Existing vs candidate gains
    # ======================================

    fig2, ax2 = plt.subplots(
        figsize=(11, 6)
    )

    comparable = [

        item for item in plot_examples

        if item["candidate"] is not None

    ]

    if comparable:

        example = next(

            (

                item for item in comparable

                if item["decision"] == "APPROVE"

            ),

            comparable[0]

        )

        # Use matching noise seed for both
        # waveforms in this comparison.

        candidate = example["candidate"]

        reference = simulate(

            kp=example["event"].existing_kp,

            ki=example["event"].existing_ki,

            scenario=candidate["scenario_config"],

            dt=example["event"].dt

        )

        ax2.plot(

            reference["time"] * 1000,

            reference["voltage"],

            label="Existing PI gains"

        )

        ax2.plot(

            candidate["time"] * 1000,

            candidate["voltage"],

            label="Candidate PI gains"

        )

        ax2.axhline(

            V_REF,

            linestyle="--",

            color="gray",

            label="Reference voltage"

        )

        ax2.axhline(

            V_MIN,

            linestyle=":",

            color="red"

        )

        ax2.axhline(

            V_MAX,

            linestyle=":",

            color="red"

        )

        ax2.set_title(

            "Replay Comparison | "

            + example["scenario"]

            + " | "

            + example["decision"]

        )

        ax2.legend()

    else:

        ax2.text(

            0.5, 0.5,

            "No eligible candidate replay",

            ha="center",

            va="center",

            transform=ax2.transAxes

        )

        ax2.set_title(
            "Existing vs Candidate PI Gains"
        )

    ax2.set_xlabel("Time (ms)")

    ax2.set_ylabel("DC-link voltage (V)")

    ax2.grid(True, alpha=0.3)

    fig2.tight_layout()

    fig2.savefig(

        output_dir / "gate3_replay_comparison.png",

        dpi=150

    )

    # ======================================
    # Graph 3: Robustness case improvements
    # ======================================

    fig3, ax3 = plt.subplots(
        figsize=(12, 6)
    )

    if not replay_df.empty:

        labels = [

            f"{row.scenario}\n"

            f"Rank {row.rank} | "

            f"C={row.capacitance_factor:.2f} "

            f"Seed={row.seed}"

            for row in replay_df.itertuples()

        ]

        colors = [

            "green" if passed else "red"

            for passed in replay_df["passed"]

        ]

        ax3.bar(

            np.arange(len(replay_df)),

            replay_df["improvement_pct"],

            color=colors

        )

        ax3.set_xticks(
            np.arange(len(replay_df))
        )

        ax3.set_xticklabels(

            labels,

            rotation=90,

            fontsize=7

        )

        ax3.axhline(

            REPLAY_MIN_IMPROVEMENT_PCT,

            color="black",

            linestyle="--",

            label="Required improvement"

        )

        ax3.legend()

    else:

        ax3.text(

            0.5, 0.5,

            "No actual robustness cases executed",

            ha="center",

            va="center",

            transform=ax3.transAxes

        )

    ax3.set_ylabel(
        "Cost improvement (%)"
    )

    ax3.set_title(
        "Gate 3 Robustness Replay Results"
    )

    ax3.grid(True, axis="y", alpha=0.3)

    fig3.tight_layout()

    fig3.savefig(

        output_dir / "gate3_robustness_results.png",

        dpi=150

    )

    # ======================================
    # Final summary
    # ======================================

    print("\n" + "=" * 65)

    print("GATE 3 SUMMARY")

    print("=" * 65)

    print("\nFunctional tests:")

    print(
        test_df["decision"].value_counts()
    )

    print("\nActual AI integration decisions:")

    print(
        ai_df["decision"].value_counts()
    )

    print(

        "\nApproved candidates:",

        int(
            (ai_df["decision"] == "APPROVE").sum()
        )

    )

    print(

        "Actual robustness cases executed:",

        len(replay_df)

    )

    print(

        "\nAll functional assertions passed."

    )

    print(

        "Gate 3 replay verification completed."

    )

    plt.show()


if __name__ == "__main__":

    main()
