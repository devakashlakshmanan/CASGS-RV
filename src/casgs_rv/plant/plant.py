
import numpy as np

from casgs_rv.core.config import C_NOMINAL, TAU, I_MAX


class EVChargerPlant:

    def __init__(self, capacitance=C_NOMINAL, tau=TAU):
        self.C = capacitance
        self.tau = tau

    def dynamics(self, t, state, i_ref, p_load):

        # Extract current system states
        v_dc, i_in = state

        # Numerical protection against division by zero
        v_safe = max(v_dc, 1.0)

        # Apply current reference constraint
        i_ref = np.clip(i_ref, -I_MAX, I_MAX)

        # Calculate load current
        i_load = p_load / v_safe

        # Equation 1: DC-link voltage dynamics
        dv_dc_dt = (i_in - i_load) / self.C

        # Equation 2: Inner current-loop dynamics
        di_in_dt = (i_ref - i_in) / self.tau

        return [dv_dc_dt, di_in_dt]
