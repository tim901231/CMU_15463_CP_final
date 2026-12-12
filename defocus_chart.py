"""Live guide for the projector-defocus test: measures how much stripe contrast survives on the slanted plane.

    .venv/bin/python defocus_chart.py --mask results/scene6_plane/plane_mask.npy --out results/scene7_plane_defocus

First ~10 s: measures the sharp (in-focus) contrast. Then turn the PROJECTOR focus ring slowly; every few seconds
it prints how much contrast is left for stripes of 4, 8, 16 and 32 projector pixels (period), relative to sharp.
Target: the finest stripes (4 px, like the finest Gray-code bit) mostly washed out (<=35% left) while 16 px
stripes are still clearly visible (>=60%). Stop with Ctrl-C (or after --seconds); the last measurement is saved.
"""
import argparse
import json
import os
import time

import numpy as np

from osgd.system import RealSystem, load_setup

PERIODS = [2, 4, 8, 16]   # in code columns (1 code column = 2 projector pixels)


def square(N, P, phase=0):
    return (((np.arange(N) + phase) // (P // 2)) % 2).astype(np.float32)


def measure(system, mask):
    out = {}
    for P in PERIODS:
        a = system.capture(square(system.N, P), n_avg=1)
        b = system.capture(1 - square(system.N, P), n_avg=1)
        out[P] = float(np.median((np.abs(a - b) / (a + b + 1e-3))[mask]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", default="setup.json")
    ap.add_argument("--mask", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=360)
    args = ap.parse_args()
    mask = np.load(args.mask)
    system = RealSystem(load_setup(args.setup))
    os.makedirs(args.out, exist_ok=True)
    try:
        print("Measuring SHARP focus - please do not touch anything yet...", flush=True)
        sharp = [measure(system, mask) for _ in range(2)]
        sharp = {P: float(np.mean([s[P] for s in sharp])) for P in PERIODS}
        print("sharp contrast:", "  ".join(f"{2 * P}px {sharp[P]:.2f}" for P in PERIODS), flush=True)
        print("\n>>> NOW slowly turn the PROJECTOR focus ring (not the camera). <<<\n", flush=True)
        t0, last = time.time(), None
        while time.time() - t0 < args.seconds:
            c = measure(system, mask)
            rel = {P: c[P] / sharp[P] for P in PERIODS}
            if rel[8] < 0.4:
                hint = "TOO BLURRY - turn back a little"
            elif rel[2] <= 0.35 and rel[8] >= 0.6:
                hint = "GOOD - stop here and tell Claude"
            else:
                hint = "turn a bit more"
            print("left: " + "  ".join(f"{2 * P}px {100 * rel[P]:3.0f}%" for P in PERIODS) + "   -> " + hint,
                  flush=True)
            last = {"sharp": sharp, "defocused": c, "relative": rel}
            json.dump(last, open(os.path.join(args.out, "defocus_level.json"), "w"), indent=1)
    except KeyboardInterrupt:
        pass
    finally:
        system.close()
        print("saved", os.path.join(args.out, "defocus_level.json"), flush=True)


if __name__ == "__main__":
    main()
