"""Split an unseen-scene evaluation into "new object" and "board" pixels and score each method on both.

    .venv/bin/python analyze_scene.py runs/eval_scene1_maps

Needs the eval_*_maps.npz files written by `evaluate.py --save-maps`. The board is flat, so its
ground-truth correspondence is a smooth function of the pixel position. A robust cubic 2D
polynomial is fitted to it on the rows above the objects (--fit-rows) and extended downward, and pixels whose ground truth departs from that surface by more than
--thresh columns are labelled "object". The mask is cleaned with a morphological open/close.
Writes scene_summary.json, object_mask.png and scene_errors.png into the same folder.
"""
import argparse
import glob
import json
import os

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def poly_terms(x, y, deg=3):
    return np.stack([x ** i * y ** j for i in range(deg + 1) for j in range(deg + 1 - i)], -1)


def board_surface(gt, valid, deg=3, iters=5, fit_rows=None):
    H, W = gt.shape
    yy, xx = np.mgrid[0:H, 0:W]
    x, y = xx / W, yy / H
    A = poly_terms(x, y, deg)
    region = valid if fit_rows is None else valid & (y < fit_rows)
    use = region.copy()
    for _ in range(iters):
        coef, *_ = np.linalg.lstsq(A[use], gt[use], rcond=None)
        fit = A @ coef
        res = gt - fit
        s = 1.4826 * np.median(np.abs(res[use]))
        use = region & (np.abs(res) < max(3 * s, 1.0))
    return fit


def score(d, gt, mask, N):
    err = np.abs((d - gt + N / 2) % N - N / 2)[mask]
    return {"pixels": int(mask.sum()), "exact": float((err <= 0.5).mean()),
            "within1": float((err <= 1.5).mean()), "mae": float(err.mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--fit-rows", type=float, default=0.55,
                    help="fit the board surface only on rows above this fraction of the height (keep objects out)")
    ap.add_argument("--thresh", type=float, default=4.0, help="columns off the board surface = object")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.folder, "eval_*_maps.npz")))
    assert files, "no eval_*_maps.npz files (run evaluate.py with --save-maps)"
    runs = {os.path.basename(f)[5:-9]: dict(np.load(f)) for f in files}

    # one shared mask, from the ground truth of the first run (all runs measure the same scene)
    ref = runs[next(iter(runs))]
    gt, valid, N = ref["gt"], ref["valid"].astype(bool), ref["patterns"].shape[1]
    fit = board_surface(gt, valid, fit_rows=args.fit_rows)
    off = valid & (np.abs((gt - fit + N / 2) % N - N / 2) > args.thresh)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    obj = cv2.morphologyEx(cv2.morphologyEx(off.astype(np.uint8), cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k) > 0
    obj &= valid
    board = valid & ~cv2.dilate(obj.astype(np.uint8), k, iterations=2).astype(bool)

    summary = {}
    for name, r in runs.items():
        v = r["valid"].astype(bool)
        summary[name] = {"all": score(r["decoded"], r["gt"], v, N),
                         "object": score(r["decoded"], r["gt"], v & obj, N),
                         "board": score(r["decoded"], r["gt"], v & board, N)}
    with open(os.path.join(args.folder, "scene_summary.json"), "w") as f:
        json.dump({"object_pixels": int(obj.sum()), "board_pixels": int(board.sum()),
                   "thresh_cols": args.thresh, "methods": summary}, f, indent=1)

    print(f"object pixels {obj.sum()} ({obj.mean() * 100:.1f}% of frame), board pixels {board.sum()}")
    print(f"{'method':36s} {'object exact':>12s} {'<=1':>6s} {'MAE':>7s} | {'board exact':>11s} {'<=1':>6s} {'MAE':>7s} | {'all exact':>9s}")
    for name, s in sorted(summary.items(), key=lambda kv: -kv[1]["object"]["exact"]):
        o, b, a = s["object"], s["board"], s["all"]
        print(f"{name:36s} {o['exact'] * 100:11.1f}% {o['within1'] * 100:5.1f}% {o['mae']:7.1f} | "
              f"{b['exact'] * 100:10.1f}% {b['within1'] * 100:5.1f}% {b['mae']:7.1f} | {a['exact'] * 100:8.1f}%")

    white = ref["white"]
    ov = cv2.cvtColor(np.clip(white * 255, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    ov[obj] = (0.5 * ov[obj] + 0.5 * np.array([255, 0, 255])).astype(np.uint8)
    cv2.imwrite(os.path.join(args.folder, "object_mask.png"), ov)

    order = sorted(summary, key=lambda n: -summary[n]["object"]["exact"])
    n = len(order) + 1
    cols = 4
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(4 * cols, 3.4 * rows))
    axes = axes.ravel()
    axes[0].imshow(ov[..., ::-1])
    axes[0].set_title("scene (object in magenta)")
    for ax, name in zip(axes[1:], order):
        r = runs[name]
        err = np.abs((r["decoded"] - r["gt"] + N / 2) % N - N / 2)
        v = r["valid"].astype(bool)
        vis = np.zeros(err.shape + (3,), np.uint8)
        vis[v & (err <= 0.5)] = (0, 200, 0)
        vis[v & (err > 0.5) & (err <= 1.5)] = (255, 200, 0)
        vis[v & (err > 1.5)] = (255, 0, 0)
        ax.imshow(vis)
        cnt = cv2.findContours(obj.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
        for c in cnt:
            if len(c) > 20:
                ax.plot(c[:, 0, 0], c[:, 0, 1], "w-", lw=0.8)
        o = summary[name]["object"]
        ax.set_title(f"{name}\nobject: {o['exact'] * 100:.1f}% exact, {o['within1'] * 100:.1f}% ≤1", fontsize=9)
    for ax in axes:
        ax.axis("off")
    fig.suptitle("Unseen scene: green exact, yellow off by one, red wrong, black no ground truth", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(args.folder, "scene_errors.png"), dpi=150)


if __name__ == "__main__":
    main()
