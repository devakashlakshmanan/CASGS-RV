
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    V_TRIP_MIN,
    V_TRIP_MAX,
    I_MAX,
    DT,
    KP_BASE,
    KI_BASE,
    GAIN_MATCH_TOL,
    VOLTAGE_VIOLATION_TIME_S,
    OSCILLATION_WINDOW_S,
    OSCILLATION_MAX_PP_V,
    OSCILLATION_MIN_CROSSINGS,
    OSCILLATION_DEADBAND_V,
    HEALTHY_CONFIRMATION_S,
    RECOVERY_TIMEOUT_S,
    CURRENT_SAFETY_TOL_A,
    FALLBACK_KP,
    FALLBACK_KI,
    RUNTIME_LOG_PATH
)


class RuntimeSafetyMonitor:

    def __init__(
        self,
        manager,
        dt=DT
    ):

        self.manager = manager

        self.controller = manager.controller

        self.dt = dt

        self.state = "NORMAL"

        self.ai_locked = False

        self.tripped = False

        self.violation_since = None

        self.healthy_since = None

        self.recovery_start = None

        self.history = []

        self.last_accepted_gains = (
            self.controller.kp,
            self.controller.ki
        )

        self.rollback_gains = (
            self.last_accepted_gains
        )

        self.observed_gains = (
            self.last_accepted_gains
        )

        window_size = max(
            2,
            int(round(
                OSCILLATION_WINDOW_S / dt
            ))
        )

        self.voltage_window = deque(
            maxlen=window_size
        )

    def log(self, t, action, reason):

        record = {

            "time_s": float(t),

            "state": self.state,

            "action": action,

            "reason": reason,

            "active_kp":
                self.controller.kp,

            "active_ki":
                self.controller.ki,

            "rollback_kp":
                self.rollback_gains[0],

            "rollback_ki":
                self.rollback_gains[1],

            "ai_locked":
                self.ai_locked

        }

        self.history.append(record)

        return record

    def trip(self, t, reason):

        self.manager.cancel_deployment(
            t,
            reason
        )

        self.state = "TRIPPED"

        self.tripped = True

        self.ai_locked = True

        return self.log(
            t,
            "TRIP",
            reason
        )

    def detect_oscillation(self):

        if (
            len(self.voltage_window)
            < self.voltage_window.maxlen
        ):

            return False

        voltage = np.asarray(
            self.voltage_window
        )

        peak_to_peak = np.ptp(voltage)

        error = voltage - V_REF

        # Ignore small noise around reference.

        significant = error[
            np.abs(error)
            > OSCILLATION_DEADBAND_V
        ]

        signs = np.sign(significant)

        crossings = int(
            np.sum(
                signs[1:] != signs[:-1]
            )
        )

        return bool(

            peak_to_peak
            > OSCILLATION_MAX_PP_V

            and crossings
            >= OSCILLATION_MIN_CROSSINGS

        )

    def start_rollback(self, t, reason):

        self.ai_locked = True

        self.state = "ROLLBACK"

        self.recovery_start = float(t)

        self.healthy_since = None

        self.voltage_window.clear()

        result = self.manager.request_recovery(

            kp=self.rollback_gains[0],

            ki=self.rollback_gains[1],

            t=t,

            reason=reason

        )

        self.log(
            t,
            "ROLLBACK_REQUEST",
            reason
        )

        if result["decision"] == "HOLD":

            return self.start_fallback(
                t,
                "Rollback path unavailable."
            )

        return result

    def start_fallback(self, t, reason):

        self.state = "FALLBACK"

        self.ai_locked = True

        self.recovery_start = float(t)

        self.healthy_since = None

        self.voltage_window.clear()

        result = self.manager.request_recovery(

            kp=FALLBACK_KP,

            ki=FALLBACK_KI,

            t=t,

            reason=reason

        )

        self.log(
            t,
            "FALLBACK_REQUEST",
            reason
        )

        if result["decision"] == "HOLD":

            return self.trip(
                t,
                "Verified fallback path unavailable."
            )

        return result

    
    def observe_gain_change(self, t):

        active = (
            self.controller.kp,
            self.controller.ki
        )

        if not np.allclose(
            active,
            self.observed_gains,
            atol=GAIN_MATCH_TOL,
            rtol=0.0
        ):

            # Preserve the last confirmed gains
            # when a new deployment begins.

            if (
                self.state == "NORMAL"
                and np.allclose(
                    self.observed_gains,
                    self.last_accepted_gains,
                    atol=GAIN_MATCH_TOL,
                    rtol=0.0
                )
            ):

                self.rollback_gains = (
                    self.last_accepted_gains
                )

            self.observed_gains = active

            self.healthy_since = None

            self.voltage_window.clear()

            self.log(
                t,
                "GAIN_CHANGE",
                "Active controller gains changed."
            )

    def update(
        self,
        t,
        voltage,
        current,
        measured_voltage,
        sensor_healthy=True
    ):

        if self.tripped:

            return "TRIPPED"

        # ==================================
        # Independent hard protection
        # ==================================

        if not np.isfinite([

            voltage,
            current,
            measured_voltage

        ]).all():

            self.trip(
                t,
                "Non-finite critical measurement."
            )

            return self.state

        if (
            voltage <= V_TRIP_MIN
            or voltage >= V_TRIP_MAX
        ):

            self.trip(
                t,
                "Hard voltage limit exceeded."
            )

            return self.state

        if (
            abs(current)
            > I_MAX + CURRENT_SAFETY_TOL_A
        ):

            self.trip(
                t,
                "Hard current limit exceeded."
            )

            return self.state

        if not sensor_healthy:

            self.trip(
                t,
                "Critical sensor health failure."
            )

            return self.state

        # ==================================
        # Monitor gain changes
        # ==================================

        self.observe_gain_change(t)

        # ==================================
        # Voltage violation monitoring
        # ==================================

        voltage_violation = bool(

            voltage < V_MIN

            or voltage > V_MAX

        )

        if voltage_violation:

            if self.violation_since is None:

                self.violation_since = float(t)

        else:

            self.violation_since = None

        persistent_violation = bool(

            self.violation_since is not None

            and t - self.violation_since
            >= VOLTAGE_VIOLATION_TIME_S

        )

        # ==================================
        # Oscillation monitoring
        # ==================================

        self.voltage_window.append(
            measured_voltage
        )

        oscillation = self.detect_oscillation()

        abnormal = bool(

            persistent_violation

            or oscillation

        )

        healthy = bool(

            not voltage_violation

            and not oscillation

            and abs(voltage - V_REF)
            <= 0.02 * V_REF

        )

        if healthy:

            if self.healthy_since is None:

                self.healthy_since = float(t)

        else:

            self.healthy_since = None

        healthy_confirmed = bool(

            self.healthy_since is not None

            and t - self.healthy_since
            >= HEALTHY_CONFIRMATION_S

        )

        # ==================================
        # Normal operation
        # ==================================

        if self.state == "NORMAL":

            if abnormal:

                reason = (

                    "Persistent voltage violation."

                    if persistent_violation

                    else "Excessive oscillation."

                )

                self.start_rollback(
                    t,
                    reason
                )

                return self.state

            # Confirm newly deployed gains
            # only after healthy operation.

            if (

                healthy_confirmed

                and not self.manager.pending_path

                and self.manager.state
                == "COMPLETE"

            ):

                active = (

                    self.controller.kp,

                    self.controller.ki

                )

                if (

                    self.manager.find_verified_index(
                        *active
                    ) is not None

                    and not np.allclose(

                        active,

                        self.last_accepted_gains,

                        atol=GAIN_MATCH_TOL,

                        rtol=0.0

                    )

                ):

                    self.rollback_gains = (
                        self.last_accepted_gains
                    )

                    self.last_accepted_gains = (
                        active
                    )

                    self.log(
                        t,
                        "GAINS_CONFIRMED",
                        "Healthy operation confirmed."
                    )

        # ==================================
        # Rollback and fallback supervision
        # ==================================

        elif self.state in (
            "ROLLBACK",
            "FALLBACK"
        ):

            target = (

                self.rollback_gains

                if self.state == "ROLLBACK"

                else (
                    FALLBACK_KP,
                    FALLBACK_KI
                )

            )

            target_reached = np.allclose(

                [
                    self.controller.kp,
                    self.controller.ki
                ],

                target,

                atol=GAIN_MATCH_TOL,

                rtol=0.0

            )

            if (

                healthy_confirmed

                and target_reached

                and not self.manager.pending_path

            ):

                previous_state = self.state

                self.state = "RECOVERED"

                self.log(

                    t,

                    "RECOVERY_COMPLETE",

                    previous_state
                    + " completed successfully."

                )

                return self.state

            if (

                t - self.recovery_start

                >= RECOVERY_TIMEOUT_S

            ):

                if self.state == "ROLLBACK":

                    self.start_fallback(

                        t,

                        "Rollback recovery timeout."

                    )

                else:

                    self.trip(

                        t,

                        "Fallback recovery timeout."

                    )

        # ==================================
        # Recovered operation
        # ==================================

        elif self.state == "RECOVERED":

            # AI remains locked after recovery.

            if abnormal:

                self.start_fallback(

                    t,

                    "Abnormal condition after recovery."

                )

        return self.state

    def save_log(
        self,
        path=RUNTIME_LOG_PATH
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
