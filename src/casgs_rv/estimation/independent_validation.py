
from dataclasses import dataclass

import numpy as np

from scipy.integrate import trapezoid

from casgs_rv.core.config import (
    RLS_C_MIN,
    RLS_C_MAX,
    RLS_MIN_DELTA_V,
    RLS_FILTER_WINDOW_S,
    RLS_INDEPENDENT_MAX_RESIDUAL,
    RLS_INDEPENDENT_MIN_WINDOWS,
    RLS_INDEPENDENT_WINDOW_S
)

from casgs_rv.estimation.noise_robust_rls import (
    causal_moving_average
)


@dataclass
class IndependentValidationResult:

    passed: bool

    decision: str

    capacitance_f: float

    normalized_residual: float

    informative_windows: int

    reason: str


def validate_capacitance(
    result,
    estimated_capacitance,
    sensor_delay_s=0.0
):

    def hold(reason, residual=float("inf"),
             windows=0):

        return IndependentValidationResult(
            passed=False,
            decision="HOLD",
            capacitance_f=estimated_capacitance,
            normalized_residual=residual,
            informative_windows=windows,
            reason=reason
        )

    if (
        not np.isfinite(estimated_capacitance)
        or not RLS_C_MIN
        <= estimated_capacitance
        <= RLS_C_MAX
    ):

        return hold(
            "Invalid capacitance estimate."
        )

    if result.get("tripped", False):

        return hold(
            "Validation event was interrupted."
        )

    time = np.asarray(
        result["time"], dtype=float
    )

    voltage = np.asarray(
        result["measured_voltage"],
        dtype=float
    )

    current = np.asarray(
        result["current"], dtype=float
    )

    load = np.asarray(
        result["load"], dtype=float
    )

    if not (
        len(time)
        == len(voltage)
        == len(current)
        == len(load)
    ):

        return hold(
            "Measurement length mismatch."
        )

    if len(time) < 3:

        return hold(
            "Insufficient measurements."
        )

    if not np.isfinite(
        np.concatenate(
            [time, voltage, current, load]
        )
    ).all():

        return hold(
            "Invalid measurements."
        )

    dt = time[1] - time[0]

    if (
        dt <= 0
        or not np.isfinite(sensor_delay_s)
        or sensor_delay_s < 0
        or not np.allclose(np.diff(time), dt)
    ):

        return hold(
            "Invalid measurement timing."
        )

    delay_steps = int(
        round(sensor_delay_s / dt)
    )

    if delay_steps >= len(time) - 2:

        return hold(
            "Excessive measurement delay."
        )

    if delay_steps > 0:

        time = time[:-delay_steps]

        voltage = voltage[delay_steps:]

        current = current[:-delay_steps]

        load = load[:-delay_steps]

    if np.any(voltage <= 0):

        return hold(
            "Invalid voltage measurements."
        )

    net_current = (
        current - load / voltage
    )

    filter_samples = max(
        1,
        int(round(
            RLS_FILTER_WINDOW_S / dt
        ))
    )

    if len(time) < filter_samples:

        return hold(
            "Insufficient filter samples."
        )

    voltage = causal_moving_average(
        voltage,
        filter_samples
    )

    net_current = causal_moving_average(
        net_current,
        filter_samples
    )

    time = time[filter_samples - 1:]

    window_steps = max(
        2,
        int(round(
            RLS_INDEPENDENT_WINDOW_S / dt
        ))
    )

    measured_charge = []

    predicted_charge = []

    # Leave a filter-length gap between
    # windows to avoid shared raw samples.

    stride = window_steps + filter_samples

    for end in range(
        window_steps,
        len(time),
        stride
    ):

        start = end - window_steps

        delta_voltage = (
            voltage[end] - voltage[start]
        )

        if (
            abs(delta_voltage)
            < RLS_MIN_DELTA_V
        ):

            continue

        charge = trapezoid(

            net_current[start:end + 1],

            time[start:end + 1]

        )

        predicted = (
            estimated_capacitance
            * delta_voltage
        )

        measured_charge.append(charge)

        predicted_charge.append(predicted)

    count = len(measured_charge)

    if count < RLS_INDEPENDENT_MIN_WINDOWS:

        return hold(

            "Insufficient independent excitation.",

            windows=count

        )

    measured = np.asarray(
        measured_charge
    )

    predicted = np.asarray(
        predicted_charge
    )

    denominator = np.sum(
        measured ** 2
    )

    if denominator <= 1e-12:

        return hold(
            "Insufficient charge variation.",
            windows=count
        )

    residual = float(

        np.sqrt(

            np.sum(
                (measured - predicted) ** 2
            )

            / denominator

        )

    )

    if (
        not np.isfinite(residual)
        or residual
        > RLS_INDEPENDENT_MAX_RESIDUAL
    ):

        return hold(

            "Independent residual exceeds limit.",

            residual,

            count

        )

    return IndependentValidationResult(

        passed=True,

        decision="PASS",

        capacitance_f=estimated_capacitance,

        normalized_residual=residual,

        informative_windows=count,

        reason=(
            "Frozen estimate passed "
            "independent measurement validation."
        )

    )
