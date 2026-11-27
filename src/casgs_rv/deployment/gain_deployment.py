
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    V_REF,
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    KP_RATE_LIMIT,
    KI_RATE_LIMIT,
    GAIN_UPDATE_INTERVAL_S,
    GAIN_MATCH_TOL,
    DEPLOYMENT_MAX_ERROR_V,
    DEPLOYMENT_STABLE_TIME_S,
    DEPLOYMENT_LOG_PATH
)


class GainDeploymentManager:

    def __init__(
        self,
        controller,
        safe_gain_path="results/safe_gains.csv"
    ):

        self.controller = controller

        self.safe_gains = np.empty((0, 2))

        self.pending_path = deque()

        self.history = []

        self.target = None

        self.last_update_time = None
        self.stable_since = None

        self.state = "IDLE"

        path = Path(safe_gain_path)

        if path.exists():

            try:

                df = pd.read_csv(path)

                required = {
                    "kp",
                    "ki",
                    "globally_safe"
                }

                if required.issubset(df.columns):

                    valid = (
                        df["globally_safe"]
                        .astype(str)
                        .str.lower()
                        .eq("true")
                    )

                    gains = (
                        df.loc[valid, ["kp", "ki"]]
                        .apply(
                            pd.to_numeric,
                            errors="coerce"
                        )
                        .dropna()
                        .drop_duplicates()
                        .to_numpy(dtype=float)
                    )

                    valid_bounds = (
                        np.isfinite(gains).all(axis=1)
                        & (gains[:, 0] >= KP_MIN)
                        & (gains[:, 0] <= KP_MAX)
                        & (gains[:, 1] >= KI_MIN)
                        & (gains[:, 1] <= KI_MAX)
                    )

                    self.safe_gains = gains[
                        valid_bounds
                    ]

            except (
                OSError,
                ValueError,
                pd.errors.ParserError
            ):

                self.safe_gains = np.empty((0, 2))

    def log(self, t, decision, reason, jump=0.0):

        record = {
            "time_s": float(t),
            "decision": decision,
            "reason": reason,
            "active_kp": self.controller.kp,
            "active_ki": self.controller.ki,
            "target_kp": (
                self.target[0]
                if self.target is not None
                else None
            ),
            "target_ki": (
                self.target[1]
                if self.target is not None
                else None
            ),
            "output_jump_a": jump,
            "remaining_updates": len(
                self.pending_path
            )
        }

        self.history.append(record)

        return record

    def find_verified_index(self, kp, ki):

        if len(self.safe_gains) == 0:

            return None

        matches = np.where(

            np.all(

                np.isclose(
                    self.safe_gains,
                    [kp, ki],
                    atol=GAIN_MATCH_TOL,
                    rtol=0.0
                ),

                axis=1

            )

        )[0]

        return (
            int(matches[0])
            if len(matches)
            else None
        )

    def find_transition_path(
        self,
        start_index,
        target_index
    ):

        # Breadth-first search through
        # discrete empirically verified gains.

        queue = deque([start_index])

        parents = {
            start_index: None
        }

        kp_step = (
            KP_RATE_LIMIT
            * GAIN_UPDATE_INTERVAL_S
        )

        ki_step = (
            KI_RATE_LIMIT
            * GAIN_UPDATE_INTERVAL_S
        )

        while queue:

            current = queue.popleft()

            if current == target_index:

                path = []

                node = target_index

                while parents[node] is not None:

                    path.append(
                        tuple(self.safe_gains[node])
                    )

                    node = parents[node]

                return list(reversed(path))

            difference = np.abs(
                self.safe_gains
                - self.safe_gains[current]
            )

            neighbors = np.where(
                (difference[:, 0] <= kp_step)
                & (difference[:, 1] <= ki_step)
            )[0]

            for neighbor in neighbors:

                neighbor = int(neighbor)

                if neighbor not in parents:

                    parents[neighbor] = current

                    queue.append(neighbor)

        return None

    def request_deployment(
        self,
        gate3_result,
        t
    ):

        if self.pending_path:

            return self.log(
                t,
                "HOLD",
                "Another deployment is in progress."
            )

        self.target = None

        if not (
            gate3_result.passed
            and gate3_result.decision == "APPROVE"
        ):

            return self.log(
                t,
                "HOLD",
                "Gate 3 approval unavailable."
            )

        kp = gate3_result.kp
        ki = gate3_result.ki

        if kp is None or ki is None:

            return self.log(
                t,
                "HOLD",
                "Candidate gains unavailable."
            )

        if not np.isfinite([kp, ki]).all():

            return self.log(
                t,
                "HOLD",
                "Invalid candidate gains."
            )

        if not (
            KP_MIN <= kp <= KP_MAX
            and KI_MIN <= ki <= KI_MAX
        ):

            return self.log(
                t,
                "HOLD",
                "Candidate outside gain bounds."
            )

        self.target = (float(kp), float(ki))

        start_index = self.find_verified_index(
            self.controller.kp,
            self.controller.ki
        )

        target_index = self.find_verified_index(
            kp,
            ki
        )

        if start_index is None:

            return self.log(
                t,
                "HOLD",
                "Active gains not in verified set."
            )

        if target_index is None:

            return self.log(
                t,
                "HOLD",
                "Candidate not in verified set."
            )

        path = self.find_transition_path(
            start_index,
            target_index
        )

        if path is None:

            return self.log(
                t,
                "HOLD",
                "No verified rate-limited path."
            )

        if len(path) == 0:

            return self.log(
                t,
                "NO_CHANGE",
                "Candidate already active."
            )

        self.pending_path = deque(path)

        self.last_update_time = float(t)

        self.stable_since = None

        self.state = "PENDING"

        return self.log(
            t,
            "QUEUED",
            "Verified transition path available."
        )

    def update(
        self,
        t,
        measured_voltage,
        available_current=None,
        sensor_healthy=True
    ):

        if not self.pending_path:

            return None

        if (
            not sensor_healthy
            or not np.isfinite(measured_voltage)
        ):

            self.pending_path.clear()

            self.state = "HOLD"

            return self.log(
                t,
                "HOLD",
                "Invalid sensor condition."
            )

        error = abs(
            V_REF - measured_voltage
        )

        # Pause deployment during disturbances.

        if error > DEPLOYMENT_MAX_ERROR_V:

            self.stable_since = None

            return None

        if self.stable_since is None:

            self.stable_since = float(t)

            return None

        if (
            t - self.stable_since
            < DEPLOYMENT_STABLE_TIME_S
        ):

            return None

        elapsed = (
            t - self.last_update_time
        )

        if (
            elapsed + 1e-12
            < GAIN_UPDATE_INTERVAL_S
        ):

            return None

        next_kp, next_ki = (
            self.pending_path[0]
        )

        # Independent rate-limit verification

        if (
            abs(next_kp - self.controller.kp)
            > KP_RATE_LIMIT
            * GAIN_UPDATE_INTERVAL_S
            + GAIN_MATCH_TOL

            or

            abs(next_ki - self.controller.ki)
            > KI_RATE_LIMIT
            * GAIN_UPDATE_INTERVAL_S
            + GAIN_MATCH_TOL
        ):

            self.pending_path.clear()

            self.state = "HOLD"

            return self.log(
                t,
                "HOLD",
                "Independent rate check failed."
            )

        if self.find_verified_index(
            next_kp,
            next_ki
        ) is None:

            self.pending_path.clear()

            self.state = "HOLD"

            return self.log(
                t,
                "HOLD",
                "Intermediate gain not verified."
            )

        try:

            transfer = (
                self.controller.set_gains_bumpless(
                    new_kp=next_kp,
                    new_ki=next_ki,
                    measured_voltage=measured_voltage,
                    available_current=available_current
                )
            )

        except (ValueError, RuntimeError) as exc:

            self.pending_path.clear()

            self.state = "HOLD"

            return self.log(
                t,
                "HOLD",
                str(exc)
            )

        self.pending_path.popleft()

        self.last_update_time = float(t)

        self.state = (
            "DEPLOYING"
            if self.pending_path
            else "COMPLETE"
        )

        return self.log(
            t,
            self.state,
            "Bumpless gain update applied.",
            jump=transfer["output_jump_a"]
        )


    def cancel_deployment(self, t, reason):

        self.pending_path.clear()

        self.stable_since = None

        self.state = "HOLD"

        record = self.log(
            t,
            "CANCELLED",
            reason
        )

        self.target = None

        return record

    def request_recovery(
        self,
        kp,
        ki,
        t,
        reason="Runtime safety recovery"
    ):

        self.cancel_deployment(t, reason)

        start_index = self.find_verified_index(
            self.controller.kp,
            self.controller.ki
        )

        target_index = self.find_verified_index(
            kp,
            ki
        )

        if start_index is None:

            return self.log(
                t,
                "HOLD",
                "Active gains not verified."
            )

        if target_index is None:

            return self.log(
                t,
                "HOLD",
                "Recovery gains not verified."
            )

        path = self.find_transition_path(
            start_index,
            target_index
        )

        if path is None:

            return self.log(
                t,
                "HOLD",
                "No verified recovery path."
            )

        self.target = (
            float(kp),
            float(ki)
        )

        if not path:

            self.state = "COMPLETE"

            return self.log(
                t,
                "NO_CHANGE",
                "Recovery gains already active."
            )

        self.pending_path = deque(path)

        self.last_update_time = float(t)

        self.stable_since = None

        self.state = "PENDING"

        return self.log(
            t,
            "QUEUED",
            reason
        )

    def save_log(
        self,
        path=DEPLOYMENT_LOG_PATH
    ):

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        pd.DataFrame(
            self.history
        ).to_csv(
            path,
            index=False
        )
