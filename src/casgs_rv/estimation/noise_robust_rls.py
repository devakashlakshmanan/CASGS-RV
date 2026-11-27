
import numpy as np

from casgs_rv.core.config import (
    RLS_WINDOW_S,
    RLS_FILTER_WINDOW_S,
    RLS_REFINED_STRIDE_S
)

from casgs_rv.estimation.refined_rls import (
    estimate_from_measurements
    as original_estimator
)


def causal_moving_average(values, samples):

    values = np.asarray(
        values,
        dtype=float
    )

    if samples <= 1:

        return values.copy()

    if samples > len(values):

        raise ValueError(
            "Insufficient filter samples."
        )

    cumulative = np.concatenate(
        ([0.0], np.cumsum(values))
    )

    filtered = (

        cumulative[samples:]

        - cumulative[:-samples]

    ) / samples

    return filtered


def estimate_from_measurements(
    result,
    sensor_delay_s=0.0,
    stride_s=RLS_REFINED_STRIDE_S
):

    # Preserve the original estimator
    # for comparison purposes.

    if np.isclose(
        stride_s,
        RLS_WINDOW_S
    ):

        return original_estimator(

            result=result,

            sensor_delay_s=sensor_delay_s,

            stride_s=stride_s

        )

    time = np.asarray(
        result["time"],
        dtype=float
    )

    voltage = np.asarray(
        result["measured_voltage"],
        dtype=float
    )

    current = np.asarray(
        result["current"],
        dtype=float
    )

    load = np.asarray(
        result["load"],
        dtype=float
    )

    if not (
        len(time)
        == len(voltage)
        == len(current)
        == len(load)
    ):

        raise ValueError(
            "Measurement length mismatch."
        )

    if len(time) < 3:

        raise ValueError(
            "Insufficient measurement data."
        )

    if not np.isfinite(
        np.concatenate(
            [time, voltage, current, load]
        )
    ).all():

        raise ValueError(
            "Invalid sensor measurements."
        )

    dt = time[1] - time[0]

    if (
        dt <= 0
        or sensor_delay_s < 0
        or not np.allclose(
            np.diff(time),
            dt
        )
    ):

        raise ValueError(
            "Invalid measurement timing."
        )

    delay_steps = int(
        round(sensor_delay_s / dt)
    )

    filter_samples = max(

        1,

        int(
            round(RLS_FILTER_WINDOW_S / dt)
        )

    )

    # Align all measurements to the
    # physical time of the delayed voltage.

    if delay_steps > 0:

        aligned_time = time[:-delay_steps]

        aligned_voltage = voltage[delay_steps:]

        aligned_current = current[:-delay_steps]

        aligned_load = load[:-delay_steps]

    else:

        aligned_time = time.copy()

        aligned_voltage = voltage.copy()

        aligned_current = current.copy()

        aligned_load = load.copy()

    if np.any(aligned_voltage <= 0):

        raise ValueError(
            "Invalid DC-link voltage."
        )

    # Capacitor current:
    # Icap = Iin - Pload / Vdc

    net_current = (

        aligned_current

        - aligned_load / aligned_voltage

    )

    # Apply identical causal filters
    # to voltage and capacitor current.

    filtered_voltage = causal_moving_average(

        aligned_voltage,

        filter_samples

    )

    filtered_net_current = causal_moving_average(

        net_current,

        filter_samples

    )

    filtered_load = causal_moving_average(

        aligned_load,

        filter_samples

    )

    filtered_time = aligned_time[
        filter_samples - 1:
    ]

    # Reconstruct equivalent input current
    # for compatibility with the existing
    # integral-based RLS estimator.

    equivalent_current = (

        filtered_net_current

        + filtered_load / filtered_voltage

    )

    filtered_result = {

        "time": filtered_time,

        "measured_voltage":
            filtered_voltage,

        "current":
            equivalent_current,

        "load":
            filtered_load

    }

    estimator, history, age = (

        original_estimator(

            result=filtered_result,

            sensor_delay_s=0.0,

            stride_s=stride_s

        )

    )

    # Account for sensor latency and
    # effective moving-average delay.

    filter_delay = (

        (filter_samples - 1)

        * dt / 2

    )

    age += (

        delay_steps * dt

        + filter_delay

    )

    history["filter_samples"] = (
        filter_samples
    )

    history["filter_delay_s"] = (
        filter_delay
    )

    return estimator, history, age
