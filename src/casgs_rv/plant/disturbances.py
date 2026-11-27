
from dataclasses import dataclass

import numpy as np

from casgs_rv.core.config import P_RATED, C_NOMINAL


@dataclass
class DisturbanceScenario:

    name: str = "Nominal"

    # Charging load parameters
    initial_load: float = 0.10 * P_RATED
    final_load: float = 0.20 * P_RATED

    load_step_time: float = 0.05
    load_ramp_time: float = 0.001

    # Grid voltage parameters
    grid_sag_pu: float = 1.0
    grid_sag_start: float = 0.08
    grid_sag_duration: float = 0.05

    # Sensor parameters
    noise_std: float = 0.0
    sensor_delay: float = 0.0

    # Plant parameter
    capacitance: float = C_NOMINAL

    # Reproducible random noise
    seed: int = 42

    # Simulation duration
    duration: float = 0.30

    def load_power(self, t):

        if t < self.load_step_time:
            return self.initial_load

        if self.load_ramp_time <= 0:
            return self.final_load

        # Gradual load transition
        fraction = np.clip(
            (t - self.load_step_time)
            / self.load_ramp_time,
            0.0,
            1.0
        )

        return float(
            self.initial_load
            + fraction * (
                self.final_load
                - self.initial_load
            )
        )

    def grid_voltage(self, t):

        sag_end = (
            self.grid_sag_start
            + self.grid_sag_duration
        )

        if self.grid_sag_start <= t < sag_end:
            return self.grid_sag_pu

        return 1.0


def get_scenarios():

    return [

        DisturbanceScenario(
            name="Nominal Load Step"
        ),

        DisturbanceScenario(
            name="Full Load Increase",
            initial_load=3000,
            final_load=30000
        ),

        DisturbanceScenario(
            name="Full Load Decrease",
            initial_load=30000,
            final_load=3000
        ),

        DisturbanceScenario(
            name="Grid Voltage Dip",
            initial_load=30000,
            final_load=30000,
            grid_sag_pu=0.85
        ),

        DisturbanceScenario(
            name="Sensor Noise",
            noise_std=0.5
        ),

        DisturbanceScenario(
            name="Sensor Delay",
            sensor_delay=0.001
        ),

        DisturbanceScenario(
            name="Capacitance -30%",
            initial_load=3000,
            final_load=30000,
            capacitance=0.70 * C_NOMINAL
        ),

        DisturbanceScenario(
            name="Capacitance +30%",
            initial_load=3000,
            final_load=30000,
            capacitance=1.30 * C_NOMINAL
        ),

        DisturbanceScenario(
            name="Combined Disturbances",
            initial_load=3000,
            final_load=30000,
            grid_sag_pu=0.85,
            noise_std=0.5,
            sensor_delay=0.001,
            capacitance=0.70 * C_NOMINAL
        )
    ]
