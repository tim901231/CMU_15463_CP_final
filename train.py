"""Optical SGD: auto-tune K structured-light patterns + decoder on the real system.

    # test the whole pipeline on a simulated projector-camera pair
    python train.py --sim --out runs/sim_test

    # real hardware (run check_setup.py first to create setup.json)
    python train.py --setup setup.json --K 4 --penalty eps --eps 0 --out runs/real_k4

Implements Fig. 3 (right) of Chen et al., "Auto-Tuning Structured Light by
Optical Stochastic Gradient Descent", CVPR 2020.
"""
import argparse
import json
import os
import signal
import time

import cv2
import numpy as np
import torch

from osgd.decoder import Decoder, expected_penalty, metrics
from osgd.groundtruth import measure_ground_truth
from osgd.jacobian import measure_jacobian
from osgd.system import RealSystem, SimSystem, load_setup


def low_pass(c, keep_frac=0.5):
    """Keep frequencies <= keep_frac * Nyquist (paper: band-limit to 1/2 Nyquist)."""
    N = c.shape[-1]
    F = torch.fft.rfft(c, dim=-1)
    F[..., int(keep_frac * N / 2) + 1:] = 0
    return torch.fft.irfft(F, n=N, dim=-1)


def band_limit(c, keep_frac=0.5):
    """Constrain patterns: frequencies <= keep_frac * Nyquist, values in [0,1]."""
    return torch.clamp(low_pass(c, keep_frac), 0, 1)


def build_system(args):
    if args.sim:
        return SimSystem(N=args.sim_N, H=args.sim_H, W=args.sim_W, seed=args.sim_seed, noise=args.sim_noise)
    return RealSystem(load_setup(args.setup))


def save_state(out, c, decoder, history, evolution, args, pattern_hist=None):
    np.save(os.path.join(out, "patterns.npy"), c.detach().numpy())
    torch.save(decoder.state_dict(), os.path.join(out, "decoder.pt"))
    with open(os.path.join(out, "history.json"), "w") as f:
        json.dump(history, f)
    with open(os.path.join(out, "args.json"), "w") as f:
        json.dump(vars(args), f, indent=1)
    # pattern images: K stripes, plus evolution of pattern 1 over iterations (cf. paper Fig. 6)
    pats = c.detach().numpy()
    cv2.imwrite(os.path.join(out, "patterns.png"),
                (np.repeat(pats, 40, axis=0) * 255).astype(np.uint8))
    if evolution:
        cv2.imwrite(os.path.join(out, "evolution_c1.png"),
                    (np.stack(evolution, 1) * 255).astype(np.uint8))
    if pattern_hist:
        np.save(os.path.join(out, "record", "patterns_history.npy"), np.stack(pattern_hist).astype(np.float16))


def record_snapshot(out, it, imgs, cn, decoder, gt, valid, shift, N):
    """Full-frame decode with the current patterns + decoder, saved for visualisation."""
    with torch.no_grad():
        d = decoder.decode(torch.from_numpy(imgs), torch.from_numpy(cn)).numpy()
    gt_c = np.remainder(gt - shift, N)
    e = np.abs(np.remainder(d - gt_c + N / 2, N) - N / 2)
    ev = e[valid]
    full = {"full_exact": float((ev <= 0.5).mean()), "full_within1": float((ev <= 1.5).mean()),
            "full_mae": float(ev.mean())}
    np.savez_compressed(os.path.join(out, "record", f"snap_{it:05d}.npz"), it=it, shift=shift,
                        d=d.astype(np.int16), gt=gt_c.astype(np.float32), valid=valid,
                        imgs=(np.clip(imgs, 0, 1) * 255).astype(np.uint8), patterns=cn.astype(np.float32),
                        **full)
    return full


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", default="setup.json")
    ap.add_argument("--sim", action="store_true", help="use the simulated system")
    ap.add_argument("--sim-N", type=int, default=320)
    ap.add_argument("--sim-H", type=int, default=120)
    ap.add_argument("--sim-W", type=int, default=320)
    ap.add_argument("--sim-seed", type=int, default=0)
    ap.add_argument("--sim-noise", type=float, default=0.01)
    ap.add_argument("--out", default="runs/run")
    ap.add_argument("--K", type=int, default=4, help="number of patterns / shots")
    ap.add_argument("--p", type=int, default=3, help="decoder neighbourhood (1, 3 or 5)")
    ap.add_argument("--nn", action="store_true", help="ZNCC-NN decoder (Eq. 15)")
    ap.add_argument("--penalty", default="eps", choices=["eps", "l1", "l2", "l1trunc"])
    ap.add_argument("--eps", type=float, default=0.0, help="tolerance in columns for --penalty eps")
    ap.add_argument("--iters", type=int, default=1000)
    ap.add_argument("--lr", type=float, default=0.02,
                    help="pattern learning rate (0.001 left patterns stuck at low contrast at N=960)")
    ap.add_argument("--lr-theta", type=float, default=0.001)
    ap.add_argument("--lr-decay-every", type=int, default=350)
    ap.add_argument("--tau", type=float, default=200.0, help="softmax temperature")
    ap.add_argument("--row-frac", type=float, default=0.15, help="mini-batch: fraction of image rows")
    ap.add_argument("--B", type=int, default=7, help="Jacobian column step")
    ap.add_argument("--h", type=float, default=0.1, help="Jacobian perturbation size")
    ap.add_argument("--jac-avg", type=int, default=1, help="frames averaged per Jacobian capture")
    ap.add_argument("--jac-every", type=int, default=15, help="re-measure Jacobian (and change shift)")
    ap.add_argument("--gt-every", type=int, default=50, help="re-measure ground truth")
    ap.add_argument("--gt-shifts", type=int, default=8)
    ap.add_argument("--gt-avg", type=int, default=2)
    ap.add_argument("--no-shift", action="store_true", help="disable random circular pattern shifts")
    ap.add_argument("--no-jacobian", action="store_true", help="ablation: drop the optical image-Jacobian term")
    ap.add_argument("--constraint", default="project", choices=["step", "project"],
                    help="step: low-pass each update, then clip; "
                         "project: low-pass + clip the patterns (paper-style; best in simulation)")
    ap.add_argument("--save-every", type=int, default=25)
    ap.add_argument("--record-every", type=int, default=10,
                    help="save a full-frame snapshot every n iterations for visualisation (0 = off)")
    ap.add_argument("--resume", action="store_true", help="continue from patterns/decoder in --out")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    # `kill <pid>` (SIGTERM) stops the run like Ctrl-C, so the finally-block still saves it
    def _stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _stop)

    os.makedirs(args.out, exist_ok=True)
    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    system = build_system(args)
    N, K = system.N, args.K
    print(f"N = {N} control columns, K = {K} patterns")

    c = torch.empty(K, N).uniform_(0.45, 0.55)
    decoder = Decoder(K, p=args.p, use_nn=args.nn)
    if args.resume and os.path.exists(os.path.join(args.out, "patterns.npy")):
        c = torch.from_numpy(np.load(os.path.join(args.out, "patterns.npy")))
        decoder.load_state_dict(torch.load(os.path.join(args.out, "decoder.pt")))
        print("resumed from", args.out)
    with torch.no_grad():
        c = band_limit(c)
    c.requires_grad_(True)

    opt_c = torch.optim.RMSprop([c], lr=args.lr)
    opt_t = torch.optim.RMSprop(decoder.parameters(), lr=args.lr_theta)
    sch = [torch.optim.lr_scheduler.StepLR(o, args.lr_decay_every, 0.5) for o in (opt_c, opt_t)]

    history, evolution, pattern_hist = [], [], []
    best = -1.0
    if args.record_every:
        os.makedirs(os.path.join(args.out, "record"), exist_ok=True)
    gt = valid = Jband = center = None
    shift = 0
    half = args.B // 2
    t0 = time.time()
    try:
        for it in range(args.iters):
            # ---- ground truth (many patterns, same system) -------------------------
            if it % args.gt_every == 0:
                gt, valid, amp = measure_ground_truth(system, n_shifts=args.gt_shifts, n_avg=args.gt_avg)
                hp = args.p // 2
                valid[:, :hp] = False
                valid[:, valid.shape[1] - hp:] = False
                msg = f"[it {it}] ground truth: {valid.mean() * 100:.1f}% valid pixels"
                if args.sim:
                    e = np.abs(gt - system.true_correspondence())[valid]
                    msg += f", GT error vs. truth: mean {e.mean():.3f}, 99% {np.percentile(e, 99):.3f} cols"
                print(msg)
                if valid.mean() < 0.05:
                    raise RuntimeError("almost no valid pixels: check projector/camera alignment & exposure")

            # ---- new circular shift + optical Jacobian -------------------------------
            if it % args.jac_every == 0 and args.no_jacobian:
                shift = 0 if args.no_shift else int(rng.integers(N))
            elif it % args.jac_every == 0:
                shift = 0 if args.no_shift else int(rng.integers(N))
                cn = c.detach().numpy()
                Jband = np.zeros((K,) + gt.shape + (args.B,), np.float32)
                for k in range(K):
                    Jband[k], center = measure_jacobian(system, np.roll(cn[k], shift), gt,
                                                        B=args.B, h=args.h, n_avg=args.jac_avg)

            # ---- capture K images with the current patterns ----------------------
            cn = c.detach().numpy()
            imgs = np.stack([system.capture(np.roll(cn[k], shift)) for k in range(K)])

            # ---- mini-batch of rows (each row = an independent "training scene") -
            good_rows = np.where(valid.mean(1) > 0.2)[0]
            R = max(1, int(round(args.row_frac * len(good_rows))))
            rows = np.sort(rng.choice(good_rows, R, replace=False))
            vmask = torch.from_numpy(valid[rows])
            gt_c = torch.from_numpy(np.remainder(gt[rows] - shift, N))   # truth in pattern coords

            I = torch.from_numpy(imgs[:, rows]).requires_grad_(True)
            z = decoder.scores(I, c)                                     # (R, W, N)
            loss = expected_penalty(z[vmask], gt_c[vmask], N, args.tau, args.penalty, args.eps)

            opt_c.zero_grad()
            opt_t.zero_grad()
            loss.backward()   # gives d loss/d c (direct, through the decoder) and d loss/d images

            # ---- chain rule through the optically measured Jacobian (Eq. 8) --------
            if not args.no_jacobian:
                with torch.no_grad():
                    gI = I.grad * vmask[None].float()                       # (K, R, W)
                    cols_proj = center[rows][..., None] + np.arange(args.B) - half
                    cols_c = torch.from_numpy(np.remainder(cols_proj - shift, N).reshape(-1))
                    for k in range(K):
                        contrib = gI[k][..., None] * torch.from_numpy(Jband[k][rows])
                        c.grad[k].index_add_(0, cols_c, contrib.reshape(-1))

            # ---- record (before the update, so patterns match the captured images) ---
            pattern_hist.append(cn.copy())
            full = None
            if args.record_every and (it % args.record_every == 0 or it == args.iters - 1):
                full = record_snapshot(args.out, it, imgs, cn, decoder, gt, valid, shift, N)

            c_old = c.detach().clone()
            opt_c.step()
            opt_t.step()
            for s in sch:
                s.step()
            with torch.no_grad():
                if args.constraint == "step":
                    # band-limit the *update*; clipping alone never shrinks contrast
                    c.copy_(torch.clamp(c_old + low_pass(c - c_old), 0, 1))
                else:
                    c.copy_(band_limit(c))

            # keep the best patterns/decoder seen so far (by full-frame exact %)
            if full and full["full_exact"] > best:
                best = full["full_exact"]
                np.save(os.path.join(args.out, "patterns_best.npy"), cn)
                torch.save(decoder.state_dict(), os.path.join(args.out, "decoder_best.pt"))
                with open(os.path.join(args.out, "best.json"), "w") as f:
                    json.dump({"it": it, **full}, f)

            # ---- logging ---------------------------------------------------------
            with torch.no_grad():
                d = z.argmax(-1)
                m = metrics(d[vmask], gt_c[vmask], N)
            m.update(it=it, loss=float(loss), shift=shift, t=time.time() - t0)
            if full:
                m.update(full)
            history.append(m)
            evolution.append(c.detach().numpy()[0].copy())
            if it % 5 == 0:
                print(f"it {it:4d}  loss {m['loss']:.4f}  exact {m['exact'] * 100:5.1f}%  "
                      f"<=1 {m['within1'] * 100:5.1f}%  mae {m['mae']:.2f}  "
                      f"({m['t'] / 60:.1f} min, {system.n_captures} captures)", flush=True)
            if (it + 1) % args.save_every == 0:
                save_state(args.out, c, decoder, history, evolution, args, pattern_hist)
    finally:
        save_state(args.out, c, decoder, history, evolution, args, pattern_hist)
        system.close()
        print("saved to", args.out)


if __name__ == "__main__":
    main()
