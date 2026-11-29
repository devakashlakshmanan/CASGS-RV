"""
Playback Adapter (Tasks 22, 23, 45)
Prepares peak-preserving and event-preserving downsampled playback frames
for smooth browser-side 3D animation and synchronized waveform scrubbing.
"""
import numpy as np


def build_playback_frames(adapted: dict, max_frames: int = 240) -> dict:
    """
    Create synchronized playback arrays for browser-side animation.
    Never used for engineering metric calculations.
    """
    adaptive = adapted.get("adaptive", {})
    baseline = adapted.get("baseline", {})
    t_arr = adaptive.get("time") or []
    n = len(t_arr)
    if n == 0:
        return {"count": 0, "time": [], "tripped": False, "trip_time_s": None}

    if n <= max_frames:
        indices = list(range(n))
    else:
        # Uniform grid + always include start, end, voltage peak/trough, and gain-change indices
        step = max(1, n // max_frames)
        idx_set = set(range(0, n, step))
        idx_set.add(0)
        idx_set.add(n - 1)

        v_arr = np.asarray(adaptive.get("voltage", []), dtype=float)
        if len(v_arr) == n:
            idx_set.add(int(np.argmax(v_arr)))
            idx_set.add(int(np.argmin(v_arr)))

        kp_arr = adaptive.get("kp_history") or []
        for i in range(1, min(n, len(kp_arr))):
            if kp_arr[i] != kp_arr[i - 1]:
                idx_set.add(i)

        indices = sorted(idx_set)

    def _pick(arr, default_val=0.0):
        if not arr or len(arr) < n:
            return [default_val] * len(indices)
        return [arr[i] for i in indices]

    b_v = baseline.get("voltage") or []
    b_t_len = len(b_v)
    b_v_picked = [b_v[min(i, b_t_len - 1)] if b_t_len > 0 else 800.0 for i in indices]

    tripped = bool(adaptive.get("tripped", False))
    trip_time = float(t_arr[-1]) if tripped else None

    return {
        "count": len(indices),
        "time": [t_arr[i] for i in indices],
        "voltage": _pick(adaptive.get("voltage"), 800.0),
        "measured_voltage": _pick(adaptive.get("measured_voltage"), 800.0),
        "baseline_voltage": b_v_picked,
        "current": _pick(adaptive.get("current"), 0.0),
        "load_kw": [round(float(v) / 1000.0, 3) if v is not None else 0.0 for v in _pick(adaptive.get("load"), 0.0)],
        "grid_pu": _pick(adaptive.get("grid"), 1.0),
        "kp": _pick(adaptive.get("kp_history"), adapted["specs"]["startup_kp"]),
        "ki": _pick(adaptive.get("ki_history"), adapted["specs"]["startup_ki"]),
        "tripped": tripped,
        "trip_time_s": trip_time,
        "final_safety_state": adaptive.get("final_safety_state", "NORMAL"),
    }
