
import numpy as np

from casgs_rv.core.config import (
    V_REF,
    I_MAX,
    DT,
    TAU,
    KP_BASE,
    KI_BASE,
    V_TRIP_MIN,
    V_TRIP_MAX
)

from casgs_rv.plant.plant import EVChargerPlant

from casgs_rv.control.controller import PIController

from casgs_rv.deployment.gain_deployment import (
    GainDeploymentManager
)


def simulate_adaptive(
    scenario,
    gate3_result,
    deployment_time=0.10,
    initial_kp=KP_BASE,
    initial_ki=KI_BASE,
    safe_gain_path="results/safe_gains.csv",
    dt=DT
):

    plant = EVChargerPlant(
        capacitance=scenario.capacitance,
        tau=TAU
    )

    controller = PIController(
        kp=initial_kp,
        ki=initial_ki,
        dt=dt
    )

    manager = GainDeploymentManager(
        controller=controller,
        safe_gain_path=safe_gain_path
    )

    steps = int(
        round(scenario.duration / dt)
    )

    time = np.arange(steps + 1) * dt

    voltage = np.zeros(steps + 1)

    measured_voltage = np.zeros(steps + 1)

    current = np.zeros(steps + 1)

    current_ref = np.zeros(steps + 1)

    load = np.zeros(steps + 1)

    grid = np.ones(steps + 1)

    available_current = np.zeros(steps + 1)

    kp_history = np.zeros(steps + 1)

    ki_history = np.zeros(steps + 1)

    rng = np.random.default_rng(
        scenario.seed
    )

    noise = rng.normal(
        0.0,
        scenario.noise_std,
        steps + 1
    )

    delay_steps = int(
        round(scenario.sensor_delay / dt)
    )

    voltage[0] = V_REF

    current[0] = (
        scenario.initial_load / V_REF
    )

    controller.reset(
        initial_current=current[0]
    )

    requested = False

    tripped = False

    trip_time = None

    last_index = steps

    for k in range(steps + 1):

        t = time[k]

        load[k] = scenario.load_power(t)

        grid[k] = scenario.grid_voltage(t)

        available_current[k] = (
            I_MAX * grid[k]
        )

        delayed_index = max(
            0,
            k - delay_steps
        )

        measured_voltage[k] = (
            voltage[delayed_index]
            + noise[k]
        )

        # Independent hard-trip check

        if (
            voltage[k] <= V_TRIP_MIN
            or voltage[k] >= V_TRIP_MAX
        ):

            tripped = True

            trip_time = t

            last_index = k

            manager.pending_path.clear()

            manager.state = "HOLD"

            manager.log(
                t,
                "TRIP",
                "Hard voltage limit exceeded."
            )

            kp_history[k] = controller.kp
            ki_history[k] = controller.ki

            current_ref[k] = 0.0

            break

        # Submit approved recommendation once

        if (
            not requested
            and t >= deployment_time
        ):

            manager.request_deployment(
                gate3_result,
                t
            )

            requested = True

        # Execute supervisory gain deployment

        manager.update(
            t=t,
            measured_voltage=measured_voltage[k],
            available_current=available_current[k],
            sensor_healthy=bool(
                np.isfinite(measured_voltage[k])
            )
        )

        kp_history[k] = controller.kp

        ki_history[k] = controller.ki

        # Fast conventional PI control loop

        current_ref[k] = controller.update(
            measured_voltage[k],
            available_current[k]
        )

        if k == steps:

            break

        state = np.array([
            voltage[k],
            current[k]
        ])

        def f(local_time, local_state):

            return np.asarray(
                plant.dynamics(
                    local_time,
                    local_state,
                    current_ref[k],
                    scenario.load_power(
                        local_time
                    )
                )
            )

        # Fourth-order Runge-Kutta integration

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

        if not np.isfinite(next_state).all():

            raise RuntimeError(
                "Invalid adaptive plant state."
            )

        voltage[k + 1] = next_state[0]

        current[k + 1] = next_state[1]

    end = last_index + 1

    return {

        "scenario": scenario.name,

        "scenario_config": scenario,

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

        "error": V_REF - voltage[:end],

        "kp_history": kp_history[:end],

        "ki_history": ki_history[:end],

        "kp": controller.kp,

        "ki": controller.ki,

        "initial_kp": initial_kp,

        "initial_ki": initial_ki,

        "capacitance": scenario.capacitance,

        "step_time": scenario.load_step_time,

        "deployment_time": deployment_time,

        "deployment_state": manager.state,

        "deployment_history": manager.history,

        "tripped": tripped,

        "trip_time": trip_time

    }
