"""Ground-truth pixel-to-column correspondence by multi-period phase shifting.

Optical SGD needs a correspondence map far more accurate than the K-pattern
system it optimizes (paper Sec. 4.1). We use the same projector-camera pair
with many more patterns: several sinusoid periods, each with `n_shifts`
phase shifts, unwrapped coarse-to-fine. All units are control columns.
"""
import numpy as np


def default_periods(N, finest=8.0, ratio=4.0):
    periods = [2.0 * N]  # coarsest period > N: no wrap-around ambiguity
    while periods[-1] / ratio > finest:
        periods.append(periods[-1] / ratio)
    periods.append(finest)
    return periods


def sinusoid(N, period, shift, n_shifts):
    x = np.arange(N, dtype=np.float64)
    return (0.5 + 0.5 * np.cos(2 * np.pi * x / period - 2 * np.pi * shift / n_shifts)).astype(np.float32)


def measure_ground_truth(system, periods=None, n_shifts=8, n_avg=2, amp_thresh=0.02,
                         consistency=0.25, progress=None):
    """Returns (corr, valid, amplitude): corr[y, x] = projector column (float)."""
    N = system.N
    periods = periods or default_periods(N)
    est, valid, amp_fine = None, None, None
    for li, P in enumerate(periods):
        deltas = 2 * np.pi * np.arange(n_shifts) / n_shifts
        S = C = None
        for s in range(n_shifts):
            img = system.capture(sinusoid(N, P, s, n_shifts), n_avg=n_avg).astype(np.float64)
            S = img * np.sin(deltas[s]) if S is None else S + img * np.sin(deltas[s])
            C = img * np.cos(deltas[s]) if C is None else C + img * np.cos(deltas[s])
            if progress:
                progress()
        theta = np.arctan2(S, C) % (2 * np.pi)
        amp = 2.0 / n_shifts * np.hypot(S, C)
        wrapped = theta / (2 * np.pi) * P
        if est is None:
            est = wrapped
            valid = amp > amp_thresh
        else:
            k = np.round((est - wrapped) / P)
            new = wrapped + k * P
            valid &= np.abs(new - est) < consistency * P
            valid &= amp > amp_thresh
            est = new
        amp_fine = amp
    valid &= (est >= 0) & (est < N)
    return est.astype(np.float32), valid, amp_fine.astype(np.float32)
