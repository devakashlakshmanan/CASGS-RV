
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

import time

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    GATE2_CERTAINTY_THRESHOLD,
    GP_UNCERTAINTY_REFERENCE,
    REGION_DISTANCE_REFERENCE,
    GATE2_LOG_PATH
)

from casgs_rv.estimation.sensor_health import (
    SensorHealthMonitor
)


@dataclass
class Gate2Result:

    decision: str

    passed: bool

    kp: float = None

    ki: float = None

    gp_certainty: float = 0.0

    region_certainty: float = 0.0

    sensor_certainty: float = 0.0

    overall_certainty: float = 0.0

    limiting_factor: str = ""

    reason: str = ""

    latency_ms: float = 0.0


class CertaintyGate:

    def __init__(
        self,
        threshold=GATE2_CERTAINTY_THRESHOLD
    ):

        if not np.isfinite(threshold):

            raise ValueError(
                "Invalid certainty threshold."
            )

        if not 0.0 < threshold <= 1.0:

            raise ValueError(
                "Threshold must be between 0 and 1."
            )

        self.threshold = threshold

        self.sensor_monitor = (
            SensorHealthMonitor()
        )

    def calculate_gp_certainty(
        self,
        uncertainty
    ):

        if not np.isfinite(uncertainty):

            return 0.0

        if uncertainty < 0:

            return 0.0

        score = np.exp(

            -uncertainty

            / GP_UNCERTAINTY_REFERENCE

        )

        return float(
            np.clip(score, 0.0, 1.0)
        )

    def calculate_region_certainty(
        self,
        unsafe_distance
    ):

        # Missing rejected-sample information
        # must not be treated as full certainty.
        if unsafe_distance is None:

            return 0.0

        if not np.isfinite(unsafe_distance):

            return 0.0

        if unsafe_distance < 0:

            return 0.0

        score = (

            unsafe_distance

            / REGION_DISTANCE_REFERENCE

        )

        return float(
            np.clip(score, 0.0, 1.0)
        )

    def verify(
        self,
        gate1_result,
        uncertainty_log,
        sensor_status,
        out_of_domain
    ):

        start_time = time.perf_counter()

        def finish(
            decision,
            passed,
            reason,
            gp_score=0.0,
            region_score=0.0,
            sensor_score=0.0,
            overall_score=0.0,
            limiting_factor=""
        ):

            return Gate2Result(

                decision=decision,

                passed=passed,

                kp=gate1_result.verified_kp,

                ki=gate1_result.verified_ki,

                gp_certainty=gp_score,

                region_certainty=region_score,

                sensor_certainty=sensor_score,

                overall_certainty=overall_score,

                limiting_factor=limiting_factor,

                reason=reason,

                latency_ms=(

                    time.perf_counter()

                    - start_time

                ) * 1000

            )

        # ----------------------------------
        # Check 1: Gate 1 must pass
        # ----------------------------------

        if not gate1_result.passed:

            return finish(

                "HOLD",

                False,

                "Gate 1 did not pass.",

                limiting_factor="Gate 1"

            )

        # ----------------------------------
        # Check 2: Valid verified gains
        # ----------------------------------

        gains = [

            gate1_result.verified_kp,

            gate1_result.verified_ki

        ]

        if any(gain is None for gain in gains):

            return finish(

                "HOLD",

                False,

                "Verified gains unavailable.",

                limiting_factor="Gate 1"

            )

        if not np.isfinite(gains).all():

            return finish(

                "HOLD",

                False,

                "Invalid verified gains.",

                limiting_factor="Gate 1"

            )

        # ----------------------------------
        # Check 3: GP operating domain
        # ----------------------------------

        if out_of_domain:

            return finish(

                "HOLD",

                False,

                "GP input outside training domain.",

                limiting_factor="GP domain"

            )

        # ----------------------------------
        # Check 4: GP certainty
        # ----------------------------------

        gp_score = self.calculate_gp_certainty(

            uncertainty_log

        )

        # ----------------------------------
        # Check 5: Region certainty
        # ----------------------------------

        region_score = (

            self.calculate_region_certainty(

                gate1_result.unsafe_distance

            )

        )

        # ----------------------------------
        # Check 6: Sensor certainty
        # ----------------------------------

        sensor_result = (

            self.sensor_monitor.evaluate(

                sensor_status

            )

        )

        sensor_score = sensor_result.score

        # ----------------------------------
        # Check 7: Overall certainty
        # ----------------------------------

        scores = {

            "GP": gp_score,

            "Region": region_score,

            "Sensor": sensor_score

        }

        limiting_factor = min(

            scores,

            key=scores.get

        )

        overall_score = min(
            scores.values()
        )

        if not sensor_result.valid:

            return finish(

                "HOLD",

                False,

                sensor_result.reason,

                gp_score,

                region_score,

                sensor_score,

                overall_score,

                "Sensor"

            )

        if overall_score < self.threshold:

            return finish(

                "HOLD",

                False,

                f"Insufficient {limiting_factor} certainty.",

                gp_score,

                region_score,

                sensor_score,

                overall_score,

                limiting_factor

            )

        return finish(

            "PASS",

            True,

            "All certainty requirements satisfied.",

            gp_score,

            region_score,

            sensor_score,

            overall_score,

            limiting_factor

        )


def log_gate2_decision(
    result,
    scenario="Unknown",
    log_path=GATE2_LOG_PATH
):

    log_path = Path(log_path)

    log_path.parent.mkdir(

        parents=True,

        exist_ok=True

    )

    record = {

        "timestamp": datetime.now(

            timezone.utc

        ).isoformat(),

        "scenario": scenario,

        **asdict(result)

    }

    df = pd.DataFrame([record])

    write_header = (

        not log_path.exists()

        or log_path.stat().st_size == 0

    )

    df.to_csv(

        log_path,

        mode="a",

        header=write_header,

        index=False

    )
