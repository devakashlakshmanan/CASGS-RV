
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

import time
import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    GATE1_MATCH_TOL,
    GATE1_MAX_PROJECTION_DISTANCE,
    GATE1_ALLOW_PROJECTION,
    SAFE_GAIN_PATH,
    UNSAFE_GAIN_PATH,
    GATE1_LOG_PATH
)


@dataclass
class Gate1Result:

    decision: str

    passed: bool

    proposed_kp: float
    proposed_ki: float

    verified_kp: float = None
    verified_ki: float = None

    projection_distance: float = None

    unsafe_distance: float = None

    reason: str = ""

    latency_ms: float = 0.0


class SafeGainGate:

    def __init__(
        self,
        safe_path=SAFE_GAIN_PATH,
        unsafe_path=UNSAFE_GAIN_PATH,
        allow_projection=GATE1_ALLOW_PROJECTION,
        max_projection_distance=GATE1_MAX_PROJECTION_DISTANCE
    ):

        self.safe_path = Path(safe_path)
        self.unsafe_path = Path(unsafe_path)

        self.allow_projection = allow_projection

        self.max_projection_distance = (
            max_projection_distance
        )

        if (
            not np.isfinite(max_projection_distance)
            or max_projection_distance < 0
        ):
            raise ValueError(
                "Invalid projection threshold."
            )

        self.lower_bounds = np.array([
            KP_MIN,
            KI_MIN
        ])

        self.upper_bounds = np.array([
            KP_MAX,
            KI_MAX
        ])

        self.gain_range = (
            self.upper_bounds
            - self.lower_bounds
        )

        self.ready = False

        self.load_error = ""

        self.safe_points = np.empty((0, 2))
        self.unsafe_points = np.empty((0, 2))

        self.load_reference_data()

    def normalize(self, points):

        return (
            np.asarray(points, dtype=float)
            - self.lower_bounds
        ) / self.gain_range

    def load_reference_data(self):

        self.ready = False

        try:

            if not self.safe_path.exists():

                raise FileNotFoundError(
                    "Safe gain dataset missing."
                )

            if not self.unsafe_path.exists():

                raise FileNotFoundError(
                    "Rejected gain dataset missing."
                )

            safe_df = pd.read_csv(
                self.safe_path
            )

            unsafe_df = pd.read_csv(
                self.unsafe_path
            )

            required = {
                "kp",
                "ki",
                "globally_safe"
            }

            for df in [safe_df, unsafe_df]:

                if not required.issubset(
                    df.columns
                ):

                    raise ValueError(
                        "Invalid gain dataset columns."
                    )

            # Verify stored safety labels
            safe_labels = (
                safe_df["globally_safe"]
                .astype(str)
                .str.strip()
                .str.lower()
            )

            unsafe_labels = (
                unsafe_df["globally_safe"]
                .astype(str)
                .str.strip()
                .str.lower()
            )

            if not safe_labels.eq("true").all():

                raise ValueError(
                    "Invalid admissible gain labels."
                )

            if not unsafe_labels.eq("false").all():

                raise ValueError(
                    "Invalid rejected gain labels."
                )

            self.safe_points = (
                safe_df[["kp", "ki"]]
                .drop_duplicates()
                .to_numpy(dtype=float)
            )

            self.unsafe_points = (
                unsafe_df[["kp", "ki"]]
                .drop_duplicates()
                .to_numpy(dtype=float)
            )

            # Check numerical validity and bounds
            for points in [
                self.safe_points,
                self.unsafe_points
            ]:

                if not np.isfinite(points).all():

                    raise ValueError(
                        "Non-finite gain values found."
                    )

                if (
                    np.any(points < self.lower_bounds)
                    or np.any(points > self.upper_bounds)
                ):

                    raise ValueError(
                        "Reference gain outside bounds."
                    )

            if len(self.safe_points) == 0:

                raise ValueError(
                    "No empirically admissible gains."
                )

            self.safe_normalized = self.normalize(
                self.safe_points
            )

            self.unsafe_normalized = self.normalize(
                self.unsafe_points
            )

            # Check conflicting safety labels
            for point in self.safe_normalized:

                if len(self.unsafe_normalized) > 0:

                    distances = np.linalg.norm(
                        self.unsafe_normalized - point,
                        axis=1
                    )

                    if np.min(distances) <= GATE1_MATCH_TOL:

                        raise ValueError(
                            "Conflicting safety labels."
                        )

            self.ready = True
            self.load_error = ""

        except Exception as exc:

            self.ready = False

            self.load_error = str(exc)

    def nearest_safe_gain(self, kp, ki):

        if not self.ready:

            raise RuntimeError(
                "Gate 1 reference unavailable."
            )

        candidate = self.normalize([
            kp,
            ki
        ])

        distances = np.linalg.norm(

            self.safe_normalized - candidate,

            axis=1

        )

        index = int(
            np.argmin(distances)
        )

        return (

            float(self.safe_points[index, 0]),

            float(self.safe_points[index, 1]),

            float(distances[index])

        )

    def distance_from_unsafe(self, kp, ki):

        if len(self.unsafe_points) == 0:

            # No rejected samples available
            return None

        candidate = self.normalize([
            kp,
            ki
        ])

        distances = np.linalg.norm(

            self.unsafe_normalized - candidate,

            axis=1

        )

        return float(
            np.min(distances)
        )

    def verify(self, kp, ki):

        start_time = time.perf_counter()

        def finish(
            decision,
            passed,
            reason,
            verified_kp=None,
            verified_ki=None,
            projection_distance=None,
            unsafe_distance=None
        ):

            return Gate1Result(

                decision=decision,

                passed=passed,

                proposed_kp=kp,

                proposed_ki=ki,

                verified_kp=verified_kp,

                verified_ki=verified_ki,

                projection_distance=projection_distance,

                unsafe_distance=unsafe_distance,

                reason=reason,

                latency_ms=(
                    time.perf_counter()
                    - start_time
                ) * 1000

            )

        # ----------------------------------
        # Check 1: Numerical validity
        # ----------------------------------

        try:

            kp = float(kp)
            ki = float(ki)

        except (TypeError, ValueError):

            return finish(
                "REJECT",
                False,
                "Invalid gain data type."
            )

        if not np.isfinite([kp, ki]).all():

            return finish(
                "REJECT",
                False,
                "Non-finite gain proposal."
            )

        # ----------------------------------
        # Check 2: Gain boundaries
        # ----------------------------------

        if not (
            KP_MIN <= kp <= KP_MAX
            and KI_MIN <= ki <= KI_MAX
        ):

            return finish(
                "REJECT",
                False,
                "Proposed gains outside search bounds."
            )

        # ----------------------------------
        # Check 3: Reference availability
        # ----------------------------------

        if not self.ready:

            return finish(

                "HOLD",

                False,

                self.load_error

            )

        # ----------------------------------
        # Check 4: Known rejected gains
        # ----------------------------------

        proposed_unsafe_distance = (
            self.distance_from_unsafe(
                kp,
                ki
            )
        )

        if (
            proposed_unsafe_distance is not None
            and proposed_unsafe_distance <= GATE1_MATCH_TOL
        ):

            return finish(

                "REJECT",

                False,

                "Proposal matches a rejected gain.",

                unsafe_distance=proposed_unsafe_distance

            )

        # ----------------------------------
        # Check 5: Nearest verified gain
        # ----------------------------------

        safe_kp, safe_ki, distance = (
            self.nearest_safe_gain(
                kp,
                ki
            )
        )

        verified_unsafe_distance = (
            self.distance_from_unsafe(
                safe_kp,
                safe_ki
            )
        )

        # ----------------------------------
        # Check 6: Exact verified membership
        # ----------------------------------

        if distance <= GATE1_MATCH_TOL:

            return finish(

                "ACCEPT",

                True,

                "Gain matches verified reference.",

                verified_kp=safe_kp,

                verified_ki=safe_ki,

                projection_distance=distance,

                unsafe_distance=verified_unsafe_distance

            )

        # ----------------------------------
        # Check 7: Safe gain projection
        # ----------------------------------

        if not self.allow_projection:

            return finish(

                "REJECT",

                False,

                "Projection disabled.",

                projection_distance=distance

            )

        if distance > self.max_projection_distance:

            return finish(

                "REJECT",

                False,

                "Proposal too far from verified gains.",

                projection_distance=distance

            )

        return finish(

            "PROJECT",

            True,

            "Projected onto nearest verified gain.",

            verified_kp=safe_kp,

            verified_ki=safe_ki,

            projection_distance=distance,

            unsafe_distance=verified_unsafe_distance

        )


def log_gate1_decision(
    result,
    scenario="Unknown",
    log_path=GATE1_LOG_PATH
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
