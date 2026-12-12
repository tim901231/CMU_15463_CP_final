"""Optical-domain image Jacobian (paper Sec. 3 "optical subroutine" and Sec. 4.1).

J(c,S)[m, n] = d img[m] / d c[n] is measured by projecting c and c + h*a and
differencing the images. Without indirect light J is very sparse: pixel m
only responds to columns near its correspondence. So one adjustment vector
with every B-th column perturbed yields B-sparse columns at once, and B
captures (plus one base capture) recover a B-wide band around each pixel's
correspondence.

Storage: Jband[y, x, j] is the derivative of pixel (y,x) w.r.t. projector
column  center[y,x] + j - B//2  (mod N),  center = round(ground truth).
"""
import numpy as np


def measure_jacobian(system, pattern, corr, B=7, h=0.1, n_avg=1):
    """pattern: the 1D pattern as projected (projector coordinates)."""
    N = system.N
    pattern = np.asarray(pattern, np.float32)
    # perturb towards the middle of [0,1] so c + h*sign never clips
    sign = np.where(pattern > 0.5, -1.0, 1.0).astype(np.float32)
    base = system.capture(pattern, n_avg=n_avg).astype(np.float32)
    center = np.round(corr).astype(np.int64)
    Jband = np.zeros(corr.shape + (B,), np.float32)
    half = B // 2
    for j in range(B):
        a = np.zeros(N, np.float32)
        cols = np.arange(j, N, B)
        a[cols] = sign[cols] * h
        img = system.capture(pattern + a, n_avg=n_avg).astype(np.float32)
        diff = img - base
        # which column of residue j lies in this pixel's B-wide window?
        o = (j - center) % B
        o = np.where(o > half, o - B, o)            # offset in [-half, half]
        col = (center + o) % N
        Jband_val = diff / (sign[col] * h)
        np.put_along_axis(Jband, (o + half)[..., None], Jband_val[..., None], axis=-1)
    return Jband, center
