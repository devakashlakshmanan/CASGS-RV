
import numpy as np

from casgs_rv.core.config import (
    V_REF,
    I_MAX,
    DT,
    KP_BASE,
    KI_BASE,
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    BUMPLESS_TOL_A
)


class PIController:

    def __init__(
        self,
        kp=KP_BASE,
        ki=KI_BASE,
        v_ref=V_REF,
        i_max=I_MAX,
        dt=DT
    ):

        self.kp = float(kp)
        self.ki = float(ki)

        self.v_ref = v_ref
        self.i_max = i_max
        self.dt = dt

        self.integral = 0.0
        self.last_output = 0.0

    def reset(self, initial_current=0.0):

        self.integral = (
            initial_current / self.ki
            if self.ki != 0
            else 0.0
        )

        self.last_output = float(
            np.clip(
                initial_current,
                -self.i_max,
                self.i_max
            )
        )

    def update(
        self,
        measured_voltage,
        available_current=None
    ):

        current_limit = (
            self.i_max
            if available_current is None
            else float(
                np.clip(
                    available_current,
                    0.0,
                    self.i_max
                )
            )
        )

        error = (
            self.v_ref - measured_voltage
        )

        proportional = self.kp * error

        proposed_integral = (
            self.integral
            + error * self.dt
        )

        unsaturated_output = (
            proportional
            + self.ki * proposed_integral
        )

        # Conditional integration anti-windup

        upper_windup = (
            unsaturated_output > current_limit
            and error > 0
        )

        lower_windup = (
            unsaturated_output < -current_limit
            and error < 0
        )

        if not (
            upper_windup or lower_windup
        ):

            self.integral = proposed_integral

        output = (
            proportional
            + self.ki * self.integral
        )

        self.last_output = float(
            np.clip(
                output,
                -current_limit,
                current_limit
            )
        )

        return self.last_output

    def set_gains_bumpless(
        self,
        new_kp,
        new_ki,
        measured_voltage,
        available_current=None
    ):

        values = [
            new_kp,
            new_ki,
            measured_voltage
        ]

        if not np.isfinite(values).all():

            raise ValueError(
                "Invalid gain update values."
            )

        # Independent firmware-style bounds

        if not (
            KP_MIN <= new_kp <= KP_MAX
            and KI_MIN <= new_ki <= KI_MAX
        ):

            raise ValueError(
                "Gain update outside permitted bounds."
            )

        if new_ki <= 0:

            raise ValueError(
                "Integral gain must be positive."
            )

        current_limit = (
            self.i_max
            if available_current is None
            else float(
                np.clip(
                    available_current,
                    0.0,
                    self.i_max
                )
            )
        )

        if not np.isfinite(current_limit):

            raise ValueError(
                "Invalid current limit."
            )

        error = (
            self.v_ref - measured_voltage
        )

        old_output = float(
            np.clip(
                self.kp * error
                + self.ki * self.integral,
                -current_limit,
                current_limit
            )
        )

        # Integral state compensation

        new_integral = (
            old_output - new_kp * error
        ) / new_ki

        if not np.isfinite(new_integral):

            raise ValueError(
                "Invalid compensated integral."
            )

        new_output = float(
            np.clip(
                new_kp * error
                + new_ki * new_integral,
                -current_limit,
                current_limit
            )
        )

        output_jump = abs(
            new_output - old_output
        )

        if output_jump > BUMPLESS_TOL_A:

            raise RuntimeError(
                "Bumpless transfer verification failed."
            )

        # Commit only after all checks pass

        self.kp = float(new_kp)
        self.ki = float(new_ki)

        self.integral = float(
            new_integral
        )

        self.last_output = new_output

        return {
            "kp": self.kp,
            "ki": self.ki,
            "old_output_a": old_output,
            "new_output_a": new_output,
            "output_jump_a": output_jump,
            "integral": self.integral
        }
