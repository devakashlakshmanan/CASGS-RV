
from dataclasses import dataclass, replace

import numpy as np

from casgs_rv.plant.disturbances import DisturbanceScenario


@dataclass
class RecordedEvent:

    name: str

    time: np.ndarray

    measured_voltage: np.ndarray

    current: np.ndarray

    load: np.ndarray

    grid: np.ndarray

    scenario: DisturbanceScenario

    existing_kp: float

    existing_ki: float

    dt: float

    tripped: bool

    complete: bool


def record_event(result):

    time = np.asarray(
        result["time"],
        dtype=float
    )

    if len(time) < 2:

        raise ValueError(
            "Insufficient event measurements."
        )

    scenario = result["scenario_config"]

    dt = float(time[1] - time[0])

    arrays = {

        "measured_voltage":
            np.asarray(
                result["measured_voltage"],
                dtype=float
            ),

        "current":
            np.asarray(
                result["current"],
                dtype=float
            ),

        "load":
            np.asarray(
                result["load"],
                dtype=float
            ),

        "grid":
            np.asarray(
                result["grid"],
                dtype=float
            )
    }

    valid = all(

        len(a) == len(time)

        and np.isfinite(a).all()

        for a in arrays.values()

    )

    complete = bool(

        valid

        and np.isfinite(time).all()

        and np.all(np.diff(time) > 0)

        and not result["tripped"]

        and time[-1] >= scenario.duration - dt

    )

    return RecordedEvent(

        name=scenario.name,

        time=time.copy(),

        measured_voltage=arrays[
            "measured_voltage"
        ].copy(),

        current=arrays["current"].copy(),

        load=arrays["load"].copy(),

        grid=arrays["grid"].copy(),

        scenario=replace(scenario),

        existing_kp=float(result["kp"]),

        existing_ki=float(result["ki"]),

        dt=dt,

        tripped=bool(result["tripped"]),

        complete=complete

    )
