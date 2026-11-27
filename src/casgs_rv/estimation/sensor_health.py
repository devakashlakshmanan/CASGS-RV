
from dataclasses import dataclass

import numpy as np

from casgs_rv.core.config import (
    SENSOR_NOISE_REFERENCE,
    SENSOR_DELAY_REFERENCE,
    SENSOR_AGE_REFERENCE,
    SENSOR_RESIDUAL_REFERENCE,
    SENSOR_VOLTAGE_MIN,
    SENSOR_VOLTAGE_MAX
)


@dataclass
class SensorStatus:

    measured_voltage: float

    noise_std: float

    delay_s: float

    sample_age_s: float

    residual_v: float

    data_available: bool = True


@dataclass
class SensorHealthResult:

    score: float

    valid: bool

    noise_score: float

    delay_score: float

    freshness_score: float

    consistency_score: float

    reason: str


class SensorHealthMonitor:

    @staticmethod
    def normalized_score(value, reference):

        return float(

            np.clip(

                1.0 - value / reference,

                0.0,

                1.0

            )

        )

    def evaluate(self, status):

        def invalid(reason):

            return SensorHealthResult(

                score=0.0,

                valid=False,

                noise_score=0.0,

                delay_score=0.0,

                freshness_score=0.0,

                consistency_score=0.0,

                reason=reason

            )

        # Check measurement availability
        if not status.data_available:

            return invalid(
                "Sensor data unavailable."
            )

        values = [

            status.measured_voltage,

            status.noise_std,

            status.delay_s,

            status.sample_age_s,

            status.residual_v

        ]

        # Check numerical validity
        if not np.isfinite(values).all():

            return invalid(
                "Non-finite sensor data."
            )

        # Reject invalid diagnostic values
        if any(value < 0 for value in [

            status.noise_std,

            status.delay_s,

            status.sample_age_s,

            status.residual_v

        ]):

            return invalid(
                "Invalid sensor diagnostics."
            )

        # Check measurement boundaries
        if not (

            SENSOR_VOLTAGE_MIN

            <= status.measured_voltage

            <= SENSOR_VOLTAGE_MAX

        ):

            return invalid(
                "Voltage outside diagnostic bounds."
            )

        # Calculate noise health score
        noise_score = self.normalized_score(

            status.noise_std,

            SENSOR_NOISE_REFERENCE

        )

        # Calculate sensor delay score
        delay_score = self.normalized_score(

            status.delay_s,

            SENSOR_DELAY_REFERENCE

        )

        # Calculate measurement freshness
        freshness_score = self.normalized_score(

            status.sample_age_s,

            SENSOR_AGE_REFERENCE

        )

        # Calculate measurement consistency
        consistency_score = self.normalized_score(

            status.residual_v,

            SENSOR_RESIDUAL_REFERENCE

        )

        # Conservative sensor health score
        overall_score = min(

            noise_score,

            delay_score,

            freshness_score,

            consistency_score

        )

        return SensorHealthResult(

            score=overall_score,

            valid=True,

            noise_score=noise_score,

            delay_score=delay_score,

            freshness_score=freshness_score,

            consistency_score=consistency_score,

            reason="Sensor diagnostics evaluated."

        )
