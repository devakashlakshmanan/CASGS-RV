
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    V_TRIP_MIN,
    V_TRIP_MAX,
    I_MAX,
    KP_BASE,
    KI_BASE
)

from casgs_rv.plant.disturbances import get_scenarios
from casgs_rv.simulation.simulation import simulate
from casgs_rv.evaluation.metrics import evaluate


# Create output folder
output_dir = Path("results")
output_dir.mkdir(exist_ok=True)


# Load predefined scenarios
scenarios = get_scenarios()

all_results = []
all_metrics = []


print("=" * 65)
print("CASGS-RV - Baseline Disturbance Testing")
print("=" * 65)


# Run all disturbance scenarios
for scenario in scenarios:

    print(
        f"\nTesting: {scenario.name}"
    )

    result = simulate(
        kp=KP_BASE,
        ki=KI_BASE,
        scenario=scenario
    )

    metrics = evaluate(result)

    all_results.append(result)
    all_metrics.append(metrics)

    print(
        f"IAE: "
        f"{metrics['iae']:.6f} V.s"
    )

    print(
        f"Maximum deviation: "
        f"{metrics['max_deviation_v']:.3f} V"
    )

    print(
        f"Settling time: "
        f"{metrics['settling_time_ms']:.3f} ms"
    )

    print(
        f"Peak current: "
        f"{metrics['peak_current_a']:.3f} A"
    )

    print(
        f"Constraint violations: "
        f"{metrics['constraint_violations']}"
    )

    print(
        f"Protection trip: "
        f"{metrics['tripped']}"
    )

    if metrics["safe"]:
        print("Status: SAFE IN THIS TEST")
    else:
        print("Status: FAILED TEST CRITERIA")


# Save performance metrics
df = pd.DataFrame(all_metrics)

df.to_csv(
    output_dir / "baseline_metrics.csv",
    index=False
)


# Print summary table
print("\n" + "=" * 65)
print("BASELINE PERFORMANCE SUMMARY")
print("=" * 65)

columns = [

    "scenario",
    "iae",
    "max_deviation_v",
    "settling_time_ms",
    "peak_current_a",
    "constraint_violations",
    "tripped",
    "safe"
]

print(
    df[columns].round(4).to_string(
        index=False
    )
)

print("\nPassed scenarios:",
      int(df["safe"].sum()))

print("Total scenarios:",
      len(df))


# Plot voltage response for every scenario
fig, axes = plt.subplots(
    3, 3,
    figsize=(16, 11)
)

for ax, result, metrics in zip(
    axes.flat,
    all_results,
    all_metrics
):

    ax.plot(
        result["time"] * 1000,
        result["voltage"],
        label="Actual voltage"
    )

    ax.axhline(
        V_REF,
        color="black",
        linestyle="--"
    )

    ax.axhline(
        V_MIN,
        color="orange",
        linestyle=":"
    )

    ax.axhline(
        V_MAX,
        color="orange",
        linestyle=":"
    )

    ax.axhline(
        V_TRIP_MIN,
        color="red",
        linestyle=":"
    )

    ax.axhline(
        V_TRIP_MAX,
        color="red",
        linestyle=":"
    )

    status = (
        "PASS"
        if metrics["safe"]
        else "FAIL"
    )

    ax.set_title(
        f"{result['scenario']} - {status}"
    )

    ax.set_xlabel("Time (ms)")
    ax.set_ylabel("Voltage (V)")

    ax.set_ylim(710, 890)
    ax.grid(True, alpha=0.3)


plt.suptitle(
    "CASGS-RV - Baseline Disturbance Responses"
)

plt.tight_layout()

plt.savefig(
    output_dir / "disturbance_responses.png",
    dpi=150
)


# Detailed combined disturbance visualization
combined = all_results[-1]

fig2, axes2 = plt.subplots(
    5, 1,
    figsize=(12, 13),
    sharex=True
)

time_ms = combined["time"] * 1000


# Graph 1: Voltage
axes2[0].plot(
    time_ms,
    combined["voltage"],
    label="Actual voltage"
)

axes2[0].plot(
    time_ms,
    combined["measured_voltage"],
    alpha=0.6,
    label="Measured voltage"
)

axes2[0].axhline(
    V_REF,
    linestyle="--",
    color="black"
)

axes2[0].axhline(
    V_MIN,
    linestyle=":",
    color="orange"
)

axes2[0].axhline(
    V_MAX,
    linestyle=":",
    color="orange"
)

axes2[0].set_ylabel("Voltage (V)")
axes2[0].legend()


# Graph 2: Current
axes2[1].plot(
    time_ms,
    combined["current"],
    label="Actual current"
)

axes2[1].plot(
    time_ms,
    combined["current_ref"],
    label="Requested current",
    linestyle="--"
)

axes2[1].plot(
    time_ms,
    combined["available_current"],
    label="Available current",
    color="red",
    linestyle=":"
)

axes2[1].set_ylabel("Current (A)")
axes2[1].legend()


# Graph 3: Charging load
axes2[2].plot(
    time_ms,
    combined["load"] / 1000,
    color="green"
)

axes2[2].set_ylabel("Load (kW)")


# Graph 4: Grid voltage
axes2[3].step(
    time_ms,
    combined["grid"],
    where="post",
    color="purple"
)

axes2[3].set_ylabel("Grid (pu)")


# Graph 5: Sensor noise
axes2[4].plot(
    time_ms,
    combined["noise"],
    color="orange"
)

axes2[4].set_ylabel("Noise (V)")
axes2[4].set_xlabel("Time (ms)")


for ax in axes2:
    ax.grid(True, alpha=0.3)


plt.suptitle(
    "CASGS-RV - Combined Disturbance Analysis"
)

plt.tight_layout()

plt.savefig(
    output_dir / "combined_disturbances.png",
    dpi=150
)

plt.show()
