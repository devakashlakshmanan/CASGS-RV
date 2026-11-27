
import numpy as np

from casgs_rv.core.config import (
    V_REF,
    P_RATED,
    C_NOMINAL,
    TAU,
    KP_BASE,
    KI_BASE,
    I_MAX,
    DT,
    V_TRIP_MIN,
    V_TRIP_MAX
)

from casgs_rv.plant.plant import EVChargerPlant
from casgs_rv.control.controller import PIController
from casgs_rv.plant.disturbances import DisturbanceScenario


def simulate(
    kp=KP_BASE,
    ki=KI_BASE,
    capacitance=C_NOMINAL,
    tau=TAU,
    initial_load=0.10 * P_RATED,
    final_load=0.20 * P_RATED,
    step_time=0.05,
    duration=0.20,
    dt=DT,
    scenario=None
):

    # Maintain compatibility with Step 3
    if scenario is None:

        scenario = DisturbanceScenario(
            name="Custom Scenario",
            initial_load=initial_load,
            final_load=final_load,
            load_step_time=step_time,
            load_ramp_time=0.0,
            capacitance=capacitance,
            duration=duration
        )

    # Initialize plant
    plant = EVChargerPlant(
        capacitance=scenario.capacitance,
        tau=tau
    )

    # Initialize PI controller
    controller = PIController(
        kp=kp,
        ki=ki,
        dt=dt
    )

    # Random noise generator
    rng = np.random.default_rng(
        scenario.seed
    )

    # Simulation time
    steps = int(
        round(scenario.duration / dt)
    )

    time = np.arange(steps + 1) * dt

    # Allocate simulation arrays
    voltage = np.zeros(steps + 1)
    measured_voltage = np.zeros(steps + 1)

    current = np.zeros(steps + 1)
    current_ref = np.zeros(steps + 1)

    load = np.zeros(steps + 1)
    grid = np.ones(steps + 1)

    available_current = np.zeros(steps + 1)
    error = np.zeros(steps + 1)

    # Generate sensor noise
    noise = rng.normal(
        0.0,
        scenario.noise_std,
        steps + 1
    )

    # Convert delay into sampling intervals
    delay_steps = int(
        round(scenario.sensor_delay / dt)
    )

    # Initialize steady-state conditions
    voltage[0] = V_REF

    current[0] = (
        scenario.initial_load / V_REF
    )

    controller.reset(
        initial_current=current[0]
    )

    tripped = False
    trip_time = None
    last_index = steps

    # Main simulation loop
    for k in range(steps + 1):

        t = time[k]

        # 1. Generate load disturbance
        load[k] = scenario.load_power(t)

        # 2. Generate grid disturbance
        grid[k] = scenario.grid_voltage(t)

        # 3. Calculate available input current
        available_current[k] = (
            I_MAX * grid[k]
        )

        # 4. Apply sensor measurement delay
        delayed_index = max(
            0,
            k - delay_steps
        )

        delayed_voltage = voltage[
            delayed_index
        ]

        # 5. Add measurement noise
        measured_voltage[k] = (
            delayed_voltage + noise[k]
        )

        # 6. Calculate actual voltage error
        error[k] = (
            V_REF - voltage[k]
        )

        # 7. Execute PI controller
        current_ref[k] = controller.update(
            measured_voltage[k],
            available_current[k]
        )

        # 8. Check independent trip limits
        if (
            voltage[k] <= V_TRIP_MIN
            or voltage[k] >= V_TRIP_MAX
        ):

            tripped = True
            trip_time = t
            last_index = k
            break

        if k == steps:
            break

        # 9. Current plant state
        state = np.array([
            voltage[k],
            current[k]
        ])

        # Plant differential equations
        def f(local_time, local_state):

            return np.array(
                plant.dynamics(
                    local_time,
                    local_state,
                    current_ref[k],
                    scenario.load_power(
                        local_time
                    )
                )
            )

        # 10. RK4 numerical integration
        k1 = f(t, state)

        k2 = f(
            t + dt / 2,
            state + dt * k1 / 2
        )

        k3 = f(
            t + dt / 2,
            state + dt * k2 / 2
        )

        k4 = f(
            t + dt,
            state + dt * k3
        )

        next_state = state + (
            dt / 6
        ) * (
            k1 + 2*k2 + 2*k3 + k4
        )

        # Numerical validity check
        if not np.all(
            np.isfinite(next_state)
        ):

            raise RuntimeError(
                "Invalid plant state detected."
            )

        # 11. Update plant states
        voltage[k + 1] = next_state[0]
        current[k + 1] = next_state[1]

    # Trim unused data after a trip
    end = last_index + 1

    return {

        "scenario": scenario.name,

        "time": time[:end],

        "voltage": voltage[:end],

        "measured_voltage":
            measured_voltage[:end],

        "current": current[:end],

        "current_ref": current_ref[:end],

        "load": load[:end],

        "grid": grid[:end],

        "available_current":
            available_current[:end],

        "noise": noise[:end],

        "error": error[:end],

        "tripped": tripped,

        "trip_time": trip_time,

        "kp": kp,

        "ki": ki,

        "capacitance":
            scenario.capacitance,

        "step_time":
            scenario.load_step_time,

        "scenario_config": scenario
    }
