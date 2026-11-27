
from dataclasses import asdict

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    RLS_WINDOW_S,
    RLS_REFINED_STRIDE_S
)

from casgs_rv.estimation.rls_estimator import CapacitanceRLS


def estimate_from_measurements(
    result,
    sensor_delay_s=0.0,
    stride_s=RLS_REFINED_STRIDE_S
):

    estimator = CapacitanceRLS()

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

    records = []

    last_update_time = None

    if len(time) < 3:

        return (
            estimator,
            pd.DataFrame(records),
            float("inf")
        )

    dt = time[1] - time[0]

    if (
        not np.isfinite(dt)
        or dt <= 0
        or stride_s <= 0
        or sensor_delay_s < 0
    ):

        raise ValueError(
            "Invalid measurement timing."
        )

    window_steps = max(
        2,
        int(round(RLS_WINDOW_S / dt))
    )

    stride_steps = max(
        1,
        int(round(stride_s / dt))
    )

    delay_steps = max(
        0,
        int(round(sensor_delay_s / dt))
    )

    # Process completed measurement
    # windows in chronological order.

    for end in range(
        window_steps + delay_steps,
        len(time),
        stride_steps
    ):

        start = end - window_steps

        voltage_slice = slice(
            start,
            end + 1
        )

        aligned_slice = slice(
            start - delay_steps,
            end - delay_steps + 1
        )

        estimate = estimator.update(

            time=time[aligned_slice],

            voltage=voltage[voltage_slice],

            current=current[aligned_slice],

            load_power=load[aligned_slice]

        )

        if estimate.updated:

            last_update_time = time[
                end - delay_steps
            ]

        records.append({

            "time_s": time[end],

            "measurement_time_s":
                time[end - delay_steps],

            "stride_s": stride_s,

            **asdict(estimate)

        })

    if last_update_time is None:

        estimate_age = float("inf")

    else:

        estimate_age = float(
            time[-1] - last_update_time
        )

    return (
        estimator,
        pd.DataFrame(records),
        estimate_age
    )
