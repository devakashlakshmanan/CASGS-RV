/**
 * RK4 fallback integrator for C * dV/dt = I_in - P_load / V
 * Used only when data.json omits precomputed waveforms.
 */
export function integratePlantRK4({
  v0 = 800.0,
  c = 0.002,
  pInit = 3000.0,
  pFinal = 15000.0,
  tStep = 0.25,
  duration = 0.8,
  kp = 1.76,
  ki = 114.5,
  steps = 200,
} = {}) {
  const dt = duration / steps;
  const time = [];
  const vdc = [];
  const current = [];
  const gridPu = [];
  let v = v0;
  let integ = pInit / v0;

  const dvdt = (vVal, iIn, pLoad) => (iIn - pLoad / Math.max(vVal, 100.0)) / c;

  for (let s = 0; s <= steps; s++) {
    const t = s * dt;
    const pLoad = t >= tStep ? pFinal : pInit;
    const err = 800.0 - v;
    integ += ki * err * dt;
    const iIn = Math.max(-45.0, Math.min(45.0, kp * err + integ));

    const k1 = dvdt(v, iIn, pLoad);
    const k2 = dvdt(v + 0.5 * dt * k1, iIn, pLoad);
    const k3 = dvdt(v + 0.5 * dt * k2, iIn, pLoad);
    const k4 = dvdt(v + dt * k3, iIn, pLoad);
    v += (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4);

    time.push(Number(t.toFixed(5)));
    vdc.push(Number(v.toFixed(2)));
    current.push(Number(iIn.toFixed(2)));
    gridPu.push(1.0);
  }
  return { time, vdc, current, grid_pu: gridPu };
}
