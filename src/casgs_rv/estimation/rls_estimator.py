
from dataclasses import dataclass

import numpy as np

from scipy.integrate import trapezoid

from casgs_rv.core.config import (
    RLS_INITIAL_C,
    RLS_C_MIN,
    RLS_C_MAX,
    RLS_FORGETTING_FACTOR,
    RLS_INITIAL_COVARIANCE,
    RLS_MIN_DELTA_V,
    RLS_MIN_UPDATES,
    RLS_STABILITY_WINDOW,
    RLS_STABILITY_TOL,
    RLS_MAX_COVARIANCE,
    RLS_MAX_RELATIVE_RESIDUAL
)


@dataclass
class RLSResult:

    capacitance_f: float

    covariance: float

    updated: bool

    converged: bool

    update_count: int

    delta_voltage: float

    residual_c: float

    reason: str


class CapacitanceRLS:

    def __init__(self):

        self.c_scale = RLS_INITIAL_C

        # Estimate normalized capacitance
        self.theta = 1.0

        self.covariance = (
            RLS_INITIAL_COVARIANCE
        )

        self.forgetting_factor = (
            RLS_FORGETTING_FACTOR
        )

        self.update_count = 0

        self.history = []

        self.converged = False

    @property
    def capacitance(self):

        return float(
            self.theta * self.c_scale
        )

    def reset(self):

        self.__init__()

    def make_result(
        self,
        updated,
        delta_voltage,
        residual,
        reason
    ):

        return RLSResult(

            capacitance_f=self.capacitance,

            covariance=float(
                self.covariance
            ),

            updated=updated,

            converged=self.converged,

            update_count=self.update_count,

            delta_voltage=float(
                delta_voltage
            ),

            residual_c=float(residual),

            reason=reason

        )

    def check_convergence(self):

        required = max(

            RLS_MIN_UPDATES,

            RLS_STABILITY_WINDOW

        )

        if self.update_count < required:

            return False

        recent = np.asarray(

            self.history[
                -RLS_STABILITY_WINDOW:
            ]

        )

        relative_spread = (

            np.ptp(recent)

            / max(abs(np.mean(recent)), 1e-12)

        )

        stable = (

            relative_spread

            <= RLS_STABILITY_TOL

        )

        covariance_valid = (

            self.covariance

            <= RLS_MAX_COVARIANCE

        )

        return bool(

            stable and covariance_valid

        )

    def update(
        self,
        time,
        voltage,
        current,
        load_power
    ):

        time = np.asarray(
            time, dtype=float
        )

        voltage = np.asarray(
            voltage, dtype=float
        )

        current = np.asarray(
            current, dtype=float
        )

        load_power = np.asarray(
            load_power, dtype=float
        )

        arrays = [

            time,

            voltage,

            current,

            load_power

        ]

        # ----------------------------------
        # Check measurement validity
        # ----------------------------------

        if any(a.ndim != 1 for a in arrays):

            self.converged = False

            return self.make_result(
                False, 0, 0,
                "Invalid measurement dimensions."
            )

        if (

            len(time) < 3

            or any(
                len(a) != len(time)
                for a in arrays
            )

        ):

            self.converged = False

            return self.make_result(
                False, 0, 0,
                "Invalid measurement window."
            )

        if not all(

            np.isfinite(a).all()

            for a in arrays

        ):

            self.converged = False

            return self.make_result(
                False, 0, 0,
                "Non-finite measurements."
            )

        if np.any(np.diff(time) <= 0):

            self.converged = False

            return self.make_result(
                False, 0, 0,
                "Invalid measurement timestamps."
            )

        if np.any(voltage <= 1.0):

            self.converged = False

            return self.make_result(
                False, 0, 0,
                "Invalid DC-link voltage."
            )

        # ----------------------------------
        # Calculate current imbalance
        # ----------------------------------

        load_current = (

            load_power / voltage

        )

        current_imbalance = (

            current - load_current

        )

        charge = float(

            trapezoid(

                current_imbalance,

                time

            )

        )

        delta_voltage = float(

            voltage[-1] - voltage[0]

        )

        # ----------------------------------
        # Insufficient excitation detection
        # ----------------------------------

        if abs(delta_voltage) < RLS_MIN_DELTA_V:

            return self.make_result(

                False,

                delta_voltage,

                0.0,

                "Insufficient voltage excitation."

            )

        # Normalize the regression target
        phi = delta_voltage

        target = charge / self.c_scale

        # ----------------------------------
        # Recursive Least Squares update
        # ----------------------------------

        denominator = (

            self.forgetting_factor

            + phi * phi * self.covariance

        )

        gain = (

            self.covariance * phi

            / denominator

        )

        innovation = (

            target - phi * self.theta

        )

        proposed_theta = (

            self.theta

            + gain * innovation

        )

        proposed_covariance = (

            self.covariance

            - gain * phi * self.covariance

        ) / self.forgetting_factor

        proposed_c = (

            proposed_theta * self.c_scale

        )

        # ----------------------------------
        # Physical boundary verification
        # ----------------------------------

        if not np.isfinite([

            proposed_c,

            proposed_covariance

        ]).all():

            self.converged = False

            return self.make_result(

                False,

                delta_voltage,

                innovation * self.c_scale,

                "Invalid parameter update."

            )

        if not (

            RLS_C_MIN

            <= proposed_c

            <= RLS_C_MAX

        ):

            self.converged = False

            return self.make_result(

                False,

                delta_voltage,

                innovation * self.c_scale,

                "Estimate outside physical bounds."

            )

        # Check model residual after update
        residual = (

            charge

            - proposed_c * delta_voltage

        )

        relative_residual = (

            abs(residual)

            / max(

                abs(charge),

                abs(proposed_c * delta_voltage),

                1e-9

            )

        )

        if (

            relative_residual

            > RLS_MAX_RELATIVE_RESIDUAL

        ):

            self.converged = False

            return self.make_result(

                False,

                delta_voltage,

                residual,

                "Excessive model residual."

            )

        # ----------------------------------
        # Accept parameter update
        # ----------------------------------

        self.theta = proposed_theta

        self.covariance = max(

            proposed_covariance,

            1e-12

        )

        self.update_count += 1

        self.history.append(
            self.capacitance
        )

        self.converged = (

            self.check_convergence()

        )

        return self.make_result(

            True,

            delta_voltage,

            residual,

            "Capacitance estimate updated."

        )
