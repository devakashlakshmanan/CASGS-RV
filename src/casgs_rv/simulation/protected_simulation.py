
import numpy as np

from casgs_rv.core.config import (
    V_REF,
    I_MAX,
    DT,
    TAU,
    KP_BASE,
    KI_BASE,
    STARTUP_KP,
    STARTUP_KI,
    REFINED_SAFE_GAIN_PATH
)

from casgs_rv.plant.plant import EVChargerPlant

from casgs_rv.control.controller import PIController

from casgs_rv.deployment.gain_deployment import (
    GainDeploymentManager
)

from casgs_rv.safety.runtime_monitor import (
    RuntimeSafetyMonitor
)


def simulate_protected(
    scenario,
    gate3_result=None,
    deployment_time=0.10,
    initial_kp=STARTUP_KP,
    initial_ki=STARTUP_KI,
    safe_gain_path=REFINED_SAFE_GAIN_PATH,
    fault_type=None,
    fault_time=0.40,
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

    monitor = RuntimeSafetyMonitor(
        manager=manager,
        dt=dt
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

    safety_states = []

    rng = np.random.default_rng(
        scenario.seed
    )

    noise = rng.normal(
        0.0,
        scenario.noise_std,
        steps + 1
    )

    delay_steps = int(round(
        scenario.sensor_delay / dt
    ))

    voltage[0] = V_REF

    current[0] = (
        scenario.initial_load / V_REF
    )

    controller.reset(
        initial_current=current[0]
    )

    requested = False

    fault_logged = False

    last_index = steps

    trip_time = None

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

        sensor_healthy = True

        # ==================================
        # Controlled fault injection
        # ==================================

        if (
            fault_type is not None
            and t >= fault_time
        ):

            if not fault_logged:

                monitor.log(

                    t,

                    "FAULT_INJECTED",

                    fault_type

                )

                fault_logged = True

            if fault_type == "sensor_failure":

                sensor_healthy = False

            elif fault_type == "sensor_nan":

                measured_voltage[k] = np.nan

            elif fault_type == "sensor_bias":

                measured_voltage[k] += 60.0

            elif fault_type == "ai_failure":

                if not monitor.ai_locked:

                    monitor.ai_locked = True

                    manager.cancel_deployment(

                        t,

                        "AI service unavailable."

                    )

                    monitor.log(

                        t,

                        "AI_FAILURE_HOLD",

                        "Existing PI remains active."

                    )

        # ==================================
        # Runtime safety monitoring
        # ==================================

        monitor.update(

            t=t,

            voltage=voltage[k],

            current=current[k],

            measured_voltage=measured_voltage[k],

            sensor_healthy=sensor_healthy

        )

        if monitor.tripped:

            trip_time = t

            last_index = k

            kp_history[k] = controller.kp

            ki_history[k] = controller.ki

            current_ref[k] = 0.0

            safety_states.append(
                monitor.state
            )

            break

        # ==================================
        # AI gain request
        # ==================================

        if (

            not requested

            and t >= deployment_time

        ):

            if (

                gate3_result is not None

                and not monitor.ai_locked

            ):

                manager.request_deployment(

                    gate3_result,

                    t

                )

            else:

                monitor.log(

                    t,

                    "AI_HOLD",

                    "No eligible AI recommendation."

                )

            requested = True

        # ==================================
        # Gain deployment or recovery
        # ==================================

        manager.update(

            t=t,

            measured_voltage=measured_voltage[k],

            available_current=available_current[k],

            sensor_healthy=sensor_healthy

        )

        kp_history[k] = controller.kp

        ki_history[k] = controller.ki

        safety_states.append(
            monitor.state
        )

        # ==================================
        # Fast conventional PI control
        # ==================================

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

        # Fourth-order Runge-Kutta solver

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

            monitor.trip(

                t,

                "Invalid numerical plant state."

            )

            trip_time = t

            last_index = k

            safety_states[-1] = "TRIPPED"

            current_ref[k] = 0.0

            break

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

        "safety_states":
            safety_states[:end],

        "kp": controller.kp,

        "ki": controller.ki,

        "capacitance":
            scenario.capacitance,

        "step_time":
            scenario.load_step_time,

        "tripped": monitor.tripped,

        "trip_time": trip_time,

        "final_safety_state":
            monitor.state,

        "ai_locked":
            monitor.ai_locked,

        "runtime_history":
            monitor.history,

        "deployment_history":
            manager.history,

        "fault_type": fault_type,

        "fault_time": fault_time

    }
