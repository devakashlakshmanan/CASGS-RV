
import numpy as np
import matplotlib.pyplot as plt

from scipy.integrate import solve_ivp

from casgs_rv.core.config import (
    P_RATED, V_REF, V_MIN, V_MAX,
    V_TRIP_MIN, V_TRIP_MAX, DT, T_END
)

from casgs_rv.plant.plant import EVChargerPlant


# Create the EV charger plant
plant = EVChargerPlant()

# Initial charging load: 10% of rated power
P_INITIAL = 0.10 * P_RATED

# Increased charging load: 20% of rated power
P_FINAL = 0.20 * P_RATED

# Disturbance occurs at 50 milliseconds
STEP_TIME = 0.05

# Initial steady-state current
I_INITIAL = P_INITIAL / V_REF

# Initial plant states
initial_state = [V_REF, I_INITIAL]


# Charging-load disturbance
def load_profile(t):

    if t < STEP_TIME:
        return P_INITIAL

    return P_FINAL


# Plant simulation function
def simulation(t, state):

    # Keep input current reference constant
    i_ref = I_INITIAL

    # Calculate charging load
    p_load = load_profile(t)

    return plant.dynamics(
        t, state, i_ref, p_load
    )


# Stop simulation if voltage reaches lower trip limit
def undervoltage_trip(t, state):
    return state[0] - V_TRIP_MIN


undervoltage_trip.terminal = True
undervoltage_trip.direction = -1


# Stop simulation if voltage reaches upper trip limit
def overvoltage_trip(t, state):
    return state[0] - V_TRIP_MAX


overvoltage_trip.terminal = True
overvoltage_trip.direction = 1


# Generate simulation time points
time_points = np.linspace(
    0, T_END, int(T_END / DT) + 1
)


# Solve plant differential equations
solution = solve_ivp(
    simulation,
    [0, T_END],
    initial_state,
    t_eval=time_points,
    max_step=DT,
    rtol=1e-7,
    atol=1e-9,
    events=[undervoltage_trip, overvoltage_trip]
)


if not solution.success:
    raise RuntimeError(solution.message)


# Extract simulation results
time = solution.t
voltage = solution.y[0]
current = solution.y[1]

# Include exact trip point if a trip occurred
for event_time, event_state in zip(
    solution.t_events, solution.y_events
):
    if len(event_time) > 0:
        if event_time[0] > time[-1]:
            time = np.append(time, event_time[0])
            voltage = np.append(voltage, event_state[0][0])
            current = np.append(current, event_state[0][1])


load = np.array([load_profile(t) for t in time])


# Display simulation results
print("=" * 50)
print("CASGS-RV - EV Charger Plant Simulation")
print("=" * 50)

print(f"Initial voltage: {voltage[0]:.2f} V")
print(f"Final voltage:   {voltage[-1]:.2f} V")
print(f"Minimum voltage: {np.min(voltage):.2f} V")
print(f"Maximum voltage: {np.max(voltage):.2f} V")
print(f"Initial current: {I_INITIAL:.2f} A")
print(f"Initial load:    {P_INITIAL / 1000:.2f} kW")
print(f"Final load:      {P_FINAL / 1000:.2f} kW")

if solution.status == 1:
    print("Status: Voltage protection trip")
else:
    print("Status: Simulation completed")

print("=" * 50)


# Plot simulation results
fig, axes = plt.subplots(3, 1, figsize=(10, 9))

# Graph 1: DC-link voltage
axes[0].plot(
    time * 1000, voltage,
    label="DC-link voltage"
)

axes[0].axhline(
    V_REF, linestyle="--",
    label="Reference voltage"
)

axes[0].axhline(
    V_MIN, color="orange", linestyle=":",
    label="Regulation limits"
)

axes[0].axhline(
    V_MAX, color="orange", linestyle=":"
)

axes[0].axhline(
    V_TRIP_MIN, color="red", linestyle=":",
    label="Hard-trip limits"
)

axes[0].axhline(
    V_TRIP_MAX, color="red", linestyle=":"
)

axes[0].set_title("DC-Link Voltage Response")
axes[0].set_ylabel("Voltage (V)")
axes[0].legend()
axes[0].grid(True)


# Graph 2: Input current
axes[1].plot(
    time * 1000, current,
    color="green"
)

axes[1].set_title("Input Current")
axes[1].set_ylabel("Current (A)")
axes[1].grid(True)


# Graph 3: Charging load
axes[2].step(
    time * 1000, load / 1000,
    where="post", color="purple"
)

axes[2].set_title("Charging Load Disturbance")
axes[2].set_ylabel("Power (kW)")
axes[2].set_xlabel("Time (ms)")
axes[2].grid(True)


# Mark disturbance time on all graphs
for ax in axes:
    ax.axvline(
        STEP_TIME * 1000,
        color="red",
        linestyle="--",
        alpha=0.5
    )

plt.suptitle("CASGS-RV - Plant Without Voltage Control")
plt.tight_layout()
plt.savefig("plant_response.png", dpi=150)
plt.show()
