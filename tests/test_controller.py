
import numpy as np
import matplotlib.pyplot as plt

from scipy.integrate import trapezoid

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

from casgs_rv.simulation.simulation import simulate


# Run conventional PI simulation
result = simulate(
    kp=0.5,
    ki=100,
    initial_load=3000,
    final_load=6000,
    step_time=0.05,
    duration=0.20
)


# Extract simulation results
time = result["time"]
voltage = result["voltage"]
current = result["current"]
current_ref = result["current_ref"]
load = result["load"]
error = result["error"]

step_time = result["step_time"]


# Extract post-disturbance data
mask = time >= step_time

post_time = time[mask]
post_voltage = voltage[mask]
post_error = error[mask]


# Performance metrics
iae = trapezoid(
    np.abs(post_error),
    post_time
)

max_deviation = np.max(
    np.abs(post_voltage - V_REF)
)

overshoot = max(
    0.0,
    np.max(post_voltage) - V_REF
)

undershoot = max(
    0.0,
    V_REF - np.min(post_voltage)
)

peak_current = np.max(
    np.abs(current)
)


# Calculate settling time within +/- 2%
tolerance = 0.02 * V_REF

outside_band = np.where(
    np.abs(post_voltage - V_REF) > tolerance
)[0]

settling_time = None

if not result["tripped"]:

    if len(outside_band) == 0:
        settling_time = 0.0

    elif outside_band[-1] < len(post_time) - 1:

        settling_time = (
            post_time[outside_band[-1] + 1]
            - step_time
        )


# Display performance results
print("=" * 55)
print("CASGS-RV - Conventional PI Controller")
print("=" * 55)

print(f"Kp: {KP_BASE}")
print(f"Ki: {KI_BASE}")

print(f"Initial voltage: {voltage[0]:.2f} V")
print(f"Final voltage:   {voltage[-1]:.2f} V")
print(f"Minimum voltage: {np.min(voltage):.2f} V")
print(f"Maximum voltage: {np.max(voltage):.2f} V")

print(f"Maximum deviation: {max_deviation:.4f} V")
print(f"Overshoot:         {overshoot:.4f} V")
print(f"Undershoot:        {undershoot:.4f} V")
print(f"Peak current:      {peak_current:.4f} A")
print(f"IAE:               {iae:.6f} V.s")

if settling_time is not None:

    print(
        f"Settling time (+/-2%): "
        f"{settling_time * 1000:.2f} ms"
    )

else:
    print("Settling time: Not established")


# Check voltage regulation band
if np.all(
    (voltage >= V_MIN) & (voltage <= V_MAX)
):
    print("Voltage regulation: WITHIN LIMITS")
else:
    print("Voltage regulation: LIMIT VIOLATION")


# Check protection status
if result["tripped"]:
    print("Protection status: TRIPPED")
else:
    print("Protection status: NO TRIP")

print("=" * 55)


# Plot results
fig, axes = plt.subplots(
    4, 1,
    figsize=(11, 11)
)


# Graph 1: DC-link voltage
axes[0].plot(
    time * 1000,
    voltage,
    label="DC-link voltage"
)

axes[0].axhline(
    V_REF,
    linestyle="--",
    color="black",
    label="800 V reference"
)

axes[0].axhline(
    V_MIN,
    linestyle=":",
    color="orange",
    label="Regulation limits"
)

axes[0].axhline(
    V_MAX,
    linestyle=":",
    color="orange"
)

axes[0].axhline(
    V_TRIP_MIN,
    linestyle=":",
    color="red",
    label="Hard-trip limits"
)

axes[0].axhline(
    V_TRIP_MAX,
    linestyle=":",
    color="red"
)

axes[0].set_title("DC-Link Voltage Regulation")
axes[0].set_ylabel("Voltage (V)")
axes[0].legend()
axes[0].grid(True)


# Graph 2: Input current
axes[1].plot(
    time * 1000,
    current,
    label="Actual input current"
)

axes[1].plot(
    time * 1000,
    current_ref,
    linestyle="--",
    label="Requested current"
)

axes[1].axhline(
    I_MAX,
    linestyle=":",
    color="red",
    label="Current limit"
)

axes[1].set_title("Input Current Response")
axes[1].set_ylabel("Current (A)")
axes[1].legend()
axes[1].grid(True)


# Graph 3: Voltage error
axes[2].plot(
    time * 1000,
    error,
    color="purple"
)

axes[2].axhline(
    0,
    linestyle="--",
    color="black"
)

axes[2].set_title("Voltage Error")
axes[2].set_ylabel("Error (V)")
axes[2].grid(True)


# Graph 4: Charging load
axes[3].step(
    time * 1000,
    load / 1000,
    where="post",
    color="green"
)

axes[3].set_title("Charging Load Disturbance")
axes[3].set_ylabel("Power (kW)")
axes[3].set_xlabel("Time (ms)")
axes[3].grid(True)


# Mark disturbance time
for ax in axes:

    ax.axvline(
        step_time * 1000,
        linestyle="--",
        color="red",
        alpha=0.5
    )


plt.suptitle(
    "CASGS-RV - Baseline PI Controller"
)

plt.tight_layout()

plt.savefig(
    "baseline_pi_response.png",
    dpi=150
)

plt.show()
