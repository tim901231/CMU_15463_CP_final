"""Capture a whole test scene for every method in ONE camera session, against ONE shared ground truth.

    .venv/bin/python capture_scene.py --out results/scene3_<name>
    .venv/bin/python capture_scene.py --sim --out /tmp/x            # dry run in simulation

Much faster than calling evaluate.py once per method (about 3 minutes instead of ~18), and it opens the
camera only once, which avoids most of the D3500 USB hangs (they happened at camera start-up). All methods
are scored against the same ground truth, measured once at the start and once at the end. The two
measurements are compared to check that nothing moved during the capture.

Writes eval_<name>_maps.npz / .json / _errors.png per method (same format as `evaluate.py --save-maps`),
scene_white.png, scene_capture.json, then runs analyze_scene.py, depth_scene.py and compare_depth.py.
For unattended runs wrap it in a watchdog: perl -e 'alarm shift; exec @ARGV' 600 .venv/bin/python ...
"""
import argparse
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np
import torch

from evaluate import baseline_patterns, gray_decode
from osgd.decoder import Decoder, metrics
from osgd.groundtruth import measure_ground_truth
from osgd.system import RealSystem, SimSystem, load_setup

LEARNED = [("results/exp3_objects", True), ("results/exp2_iso400_avg2", True), ("results/exp1_iso200_lr0.02", True)]
BASELINES = [("random", 4, {}), ("sin", 4, {}), ("mps", 4, {"period": 16.0}), ("mps", 4, {"period": 32.0}),
             ("gray", 4, {}), ("gray", 7, {}), ("gray", 10, {})]


def learned_method(run, best):
    suffix = "_best" if best else ""
    P = np.load(os.path.join(run, f"patterns{suffix}.npy")).astype(np.float32)
    targs = json.load(open(os.path.join(run, "args.json")))
    dec = Decoder(P.shape[0], p=targs["p"], use_nn=targs["nn"])
    dec.load_state_dict(torch.load(os.path.join(run, f"decoder{suffix}.pt")))
    return os.path.basename(os.path.normpath(run)) + suffix, P, dec, False


def baseline_method(kind, K, opts, N, p=3):
    P = baseline_patterns(kind, K, N, period=opts.get("period", 16.0)).astype(np.float32)
    if kind == "gray":
        return f"baseline_gray_K{K}", P, None, True
    name = f"baseline_{kind}_K{K}_p{p}" + (f"_period{opts['period']:g}" if kind == "mps" else "")
    return name, P, Decoder(K, p=p), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", default="setup.json")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-avg", type=int, default=1, help="frames per test image (ground truth always uses 2)")
    ap.add_argument("--no-analysis", action="store_true")
    ap.add_argument("--fit-rows", type=float, default=0.55, help="passed to the analysis scripts")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    system = SimSystem(N=960, H=120, W=640, seed=7) if args.sim else RealSystem(load_setup(args.setup))
    N = system.N
    methods = [learned_method(r, b) for r, b in LEARNED] + [baseline_method(k, K, o, N) for k, K, o in BASELINES]
    t0 = time.time()
    caps = {}
    try:
        print("ground truth (start) ...", flush=True)
        gt, valid, _ = measure_ground_truth(system)
        white = system.capture(np.ones(N, np.float32), n_avg=2)
        black = system.capture(np.zeros(N, np.float32), n_avg=2)
        for name, P, dec, is_gray in methods:
            imgs = np.stack([system.capture(P[k], n_avg=args.n_avg) for k in range(P.shape[0])])
            refs = None
            if is_gray:  # the method's own reference images, captured like its patterns
                refs = (system.capture(np.ones(N, np.float32), n_avg=args.n_avg),
                        system.capture(np.zeros(N, np.float32), n_avg=args.n_avg))
            caps[name] = (imgs, refs)
            print(f"  captured {name} ({P.shape[0]} patterns)", flush=True)
        print("ground truth (end) ...", flush=True)
        gt2, valid2, _ = measure_ground_truth(system)
    finally:
        system.close()

    both = valid & valid2
    drift = np.abs((gt2 - gt + N / 2) % N - N / 2)[both]
    check = {"gt_valid_start": float(valid.mean()), "gt_valid_end": float(valid2.mean()),
             "gt_drift_median_cols": float(np.median(drift)), "gt_drift_over1_frac": float((drift > 1).mean()),
             "minutes": (time.time() - t0) / 60}
    print(f"ground truth start vs end: median drift {check['gt_drift_median_cols']:.3f} columns, "
          f"{check['gt_drift_over1_frac'] * 100:.2f}% of pixels moved >1 column", flush=True)
    if check["gt_drift_over1_frac"] > 0.02:
        print("WARNING: more than 2% of pixels changed between start and end: something moved.", flush=True)
    valid = both  # score only pixels where both ground-truth measurements agree on validity
    with open(os.path.join(args.out, "scene_capture.json"), "w") as f:
        json.dump(check, f, indent=1)
    cv2.imwrite(os.path.join(args.out, "scene_white.png"), np.clip(white * 255, 0, 255).astype(np.uint8))

    for name, P, dec, is_gray in methods:
        imgs, refs = caps[name]
        if is_gray:
            d = gray_decode(imgs, refs[0], refs[1], N).astype(np.float32)
        else:
            d = dec.decode(torch.from_numpy(imgs), torch.from_numpy(P)).numpy()
        v = torch.from_numpy(valid)
        m = metrics(torch.from_numpy(d)[v], torch.from_numpy(gt)[v], N)
        print(f"{name}:  exact {m['exact'] * 100:.1f}%   within 1 col {m['within1'] * 100:.1f}%   "
              f"MAE {m['mae']:.2f} cols", flush=True)
        err = np.abs((d - gt + N / 2) % N - N / 2)
        vis = np.zeros(gt.shape + (3,), np.uint8)
        vis[valid & (err <= 0.5)] = (0, 200, 0)
        vis[valid & (err > 0.5) & (err <= 1.5)] = (0, 200, 255)
        vis[valid & (err > 1.5)] = (0, 0, 255)
        cv2.imwrite(os.path.join(args.out, f"eval_{name}_errors.png"), vis)
        np.savez_compressed(os.path.join(args.out, f"eval_{name}_maps.npz"), imgs=imgs, decoded=d, gt=gt,
                            valid=valid, white=white, black=black, patterns=P)
        with open(os.path.join(args.out, f"eval_{name}.json"), "w") as f:
            json.dump(m, f, indent=1)

    if not args.no_analysis:
        for script in ("analyze_scene.py", "depth_scene.py", "compare_depth.py"):
            subprocess.run([sys.executable, script, args.out, "--fit-rows", str(args.fit_rows)], check=False)


if __name__ == "__main__":
    main()
