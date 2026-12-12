"""Evaluate auto-tuned patterns (or a baseline) on the current scene.

    python evaluate.py --sim --run runs/sim_test --sim-seed 7     # unseen simulated board
    python evaluate.py --sim --baseline sin --K 4 --sim-seed 7
    python evaluate.py --setup setup.json --run runs/real_k4       # real test scene

Ground truth is measured with phase shifting on the same scene. Reports the
fraction of pixels with the exact column, within 1 column, and the mean
absolute error, and saves a colour-coded error map.
"""
import argparse
import json
import os

import cv2
import numpy as np
import torch

from osgd.decoder import Decoder, metrics
from osgd.groundtruth import measure_ground_truth
from osgd.system import RealSystem, SimSystem, load_setup


def mps_patterns(K, N, period=16.0):
    """Micro Phase Shifting (Gupta & Nayar 2012): K = F + 2 images for F frequencies.

    Frequencies sit in a narrow band just below 1/period: f_j = 1/period - j/L, so each
    neighbouring pair beats with period L = 1.05 N and the code is unambiguous over all
    N columns. The first frequency gets 3 phase shifts, every other one a single image.
    """
    F = K - 2
    assert F >= 1, "MPS needs K >= 3"
    L = 1.05 * N
    freqs = [1.0 / period - j / L for j in range(F)]
    x = np.arange(N, dtype=np.float64)
    pats = [0.5 + 0.5 * np.cos(2 * np.pi * freqs[0] * x - 2 * np.pi * k / 3) for k in range(3)]
    pats += [0.5 + 0.5 * np.cos(2 * np.pi * f * x) for f in freqs[1:]]
    return np.stack(pats)


def gray_patterns(K, N):
    """K-bit reflected Gray code across N columns (MSB first). Column c gets stripe index
    floor(c * 2^K / N), so each stripe is N / 2^K columns wide."""
    idx = (np.arange(N) * (1 << K)) // N
    g = idx ^ (idx >> 1)
    return np.stack([((g >> (K - 1 - k)) & 1).astype(np.float64) for k in range(K)])


def gray_decode(imgs, white, black, N):
    """Classic Gray-code decoding: threshold every image at the per-pixel mean of an all-white and an
    all-black capture, convert Gray to binary, and return the stripe centre in pattern columns."""
    K = imgs.shape[0]
    bits = imgs > 0.5 * (white + black)[None]
    g = np.zeros(imgs.shape[1:], np.int64)
    for k in range(K):
        g = (g << 1) | bits[k]
    b = g.copy()
    shift = g >> 1
    while shift.any():
        b ^= shift
        shift >>= 1
    return (b + 0.5) * N / (1 << K) - 0.5


def baseline_patterns(kind, K, N, seed=0, period=16.0):
    x = np.arange(N)
    if kind == "gray":
        return gray_patterns(K, N)
    if kind == "mps":
        return mps_patterns(K, N, period)
    if kind == "sin":       # K-step phase shifting, one period across the projector
        return np.stack([0.5 + 0.5 * np.cos(2 * np.pi * x / N - 2 * np.pi * k / K) for k in range(K)])
    if kind == "random":    # band-limited random patterns
        rng = np.random.default_rng(seed)
        P = rng.uniform(0, 1, (K, N))
        F = np.fft.rfft(P, axis=1)
        F[:, N // 4 + 1:] = 0
        P = np.fft.irfft(F, n=N, axis=1)
        P = (P - P.min(1, keepdims=True)) / np.ptp(P, axis=1, keepdims=True)
        return P
    raise ValueError(kind)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", default="setup.json")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--sim-N", type=int, default=320)
    ap.add_argument("--sim-H", type=int, default=120)
    ap.add_argument("--sim-W", type=int, default=320)
    ap.add_argument("--sim-seed", type=int, default=7)
    ap.add_argument("--sim-noise", type=float, default=0.01)
    ap.add_argument("--run", help="training output folder (patterns.npy, decoder.pt)")
    ap.add_argument("--baseline", choices=["sin", "random", "mps", "gray"])
    ap.add_argument("--mps-period", type=float, default=16.0, help="MPS base period in pattern columns")
    ap.add_argument("--best", action="store_true", help="use patterns_best.npy/decoder_best.pt of --run")
    ap.add_argument("--at-iter", type=int, help="use the patterns from this iteration (record/patterns_history.npy)")
    ap.add_argument("--K", type=int, default=4)
    ap.add_argument("--p", type=int, default=1, help="neighbourhood for baseline decoding")
    ap.add_argument("--n-avg", type=int, default=1)
    ap.add_argument("--out", default=None)
    ap.add_argument("--save-maps", action="store_true",
                    help="also save eval_<name>_maps.npz (images, decoded, ground truth, valid, white image)")
    args = ap.parse_args()

    if args.sim:
        system = SimSystem(N=args.sim_N, H=args.sim_H, W=args.sim_W, seed=args.sim_seed, noise=args.sim_noise)
    else:
        system = RealSystem(load_setup(args.setup))
    N = system.N
    try:
        if args.run:
            suffix = "_best" if args.best else ""
            P = np.load(os.path.join(args.run, f"patterns{suffix}.npy"))
            targs = json.load(open(os.path.join(args.run, "args.json")))
            dec = Decoder(P.shape[0], p=targs["p"], use_nn=targs["nn"])
            dec.load_state_dict(torch.load(os.path.join(args.run, f"decoder{suffix}.pt")))
            name = os.path.basename(os.path.normpath(args.run)) + suffix
            if args.at_iter is not None:  # decoder: the final one (its response curve g changes slowly)
                P = np.load(os.path.join(args.run, "record", "patterns_history.npy"))[args.at_iter].astype(np.float32)
                name += f"_iter{args.at_iter}"
        else:
            P = baseline_patterns(args.baseline, args.K, N, period=args.mps_period)
            dec = Decoder(args.K, p=args.p)
            name = f"baseline_{args.baseline}_K{args.K}" + ("" if args.baseline == "gray" else f"_p{args.p}")
            if args.baseline == "mps":
                name += f"_period{args.mps_period:g}"
        assert P.shape[1] == N, f"patterns have {P.shape[1]} columns, system has {N}"

        imgs = np.stack([system.capture(P[k], n_avg=args.n_avg) for k in range(P.shape[0])])
        gt, valid, _ = measure_ground_truth(system)
        if args.baseline == "gray":  # native decoding; needs 2 extra reference images (white, black)
            ref_w = system.capture(np.ones(N, np.float32), n_avg=args.n_avg)
            ref_b = system.capture(np.zeros(N, np.float32), n_avg=args.n_avg)
            d = gray_decode(imgs, ref_w, ref_b, N).astype(np.float32)
        else:
            d = dec.decode(torch.from_numpy(imgs), torch.from_numpy(P.astype(np.float32))).numpy()
        white = system.capture(np.ones(N, np.float32), n_avg=2) if args.save_maps else None
    finally:
        system.close()

    v = torch.from_numpy(valid)
    m = metrics(torch.from_numpy(d)[v], torch.from_numpy(gt)[v], N)
    print(f"{name}:  exact {m['exact'] * 100:.1f}%   within 1 col {m['within1'] * 100:.1f}%   "
          f"MAE {m['mae']:.2f} cols   (valid pixels {valid.mean() * 100:.1f}%)")

    out = args.out or (args.run if args.run else "runs")
    os.makedirs(out, exist_ok=True)
    err = np.abs((d - gt + N / 2) % N - N / 2)
    vis = np.zeros(gt.shape + (3,), np.uint8)
    vis[valid & (err <= 0.5)] = (0, 200, 0)                      # exact: green
    vis[valid & (err > 0.5) & (err <= 1.5)] = (0, 200, 255)      # off by one: yellow
    vis[valid & (err > 1.5)] = (0, 0, 255)                       # wrong: red
    cv2.imwrite(os.path.join(out, f"eval_{name}_errors.png"), vis)
    disp = np.where(valid, d / N, 0)
    cv2.imwrite(os.path.join(out, f"eval_{name}_correspondence.png"),
                cv2.applyColorMap((disp * 255).astype(np.uint8), cv2.COLORMAP_JET))
    if args.save_maps:
        np.savez_compressed(os.path.join(out, f"eval_{name}_maps.npz"), imgs=imgs, decoded=d, gt=gt,
                            valid=valid, white=white, patterns=P)
    with open(os.path.join(out, f"eval_{name}.json"), "w") as f:
        json.dump(m, f, indent=1)


if __name__ == "__main__":
    main()
