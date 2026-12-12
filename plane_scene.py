"""Slanted-plane test: how flat does each method reconstruct a flat object?

    .venv/bin/python plane_scene.py results/scene_plane

For a plane, the projector column seen at camera pixel (x, y) follows a projective (homography) relation:
    col(x, y) = (a x + b y + c) / (d x + e y + 1).
For every method, this model is fitted robustly to the method's own decoded columns on the plane pixels,
and the residual (decoded minus fitted plane, in projector columns) measures how flat the result is.
The plane pixels come from the object mask (as in analyze_scene.py); pass --min-blob to keep only the plane.
Writes plane_summary.json, plane_summary.md and plane_residuals.png.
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

from analyze_scene import board_surface
from compare_depth import LABELS
from depth_scene import wrap


def _solve(x, y, c):
    A = np.stack([x, y, np.ones_like(x), -x * c, -y * c], 1)
    p, *_ = np.linalg.lstsq(A, c, rcond=None)
    return p


def _predict(p, x, y):
    return (p[0] * x + p[1] * y + p[2]) / (p[3] * x + p[4] * y + 1)


def fit_homography_col(x, y, c, iters=400, tol=1.5, seed=0):
    """RANSAC fit of c = (a x + b y + k) / (d x + e y + 1) (a plane seen through two pinhole cameras),
    linearised as a x + b y + k - d x c - e y c = c. Robust to the large fraction of gross errors that
    4-pattern codes produce, which pull an ordinary least-squares fit off the plane."""
    rng = np.random.default_rng(seed)
    best, best_n = None, -1
    for _ in range(iters):
        i = rng.choice(c.size, 5, replace=False)
        try:
            p = _solve(x[i], y[i], c[i])
        except np.linalg.LinAlgError:
            continue
        n = int((np.abs(c - _predict(p, x, y)) < tol).sum())
        if n > best_n:
            best, best_n = p, n
    use = np.abs(c - _predict(best, x, y)) < tol
    for _ in range(3):   # refine on the inliers
        best = _solve(x[use], y[use], c[use])
        use = np.abs(c - _predict(best, x, y)) < tol
    return _predict(best, x, y), use


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--fit-rows", type=float, default=0.55)
    ap.add_argument("--min-blob", type=int, default=5000, help="smallest blob kept as the plane (pixels)")
    ap.add_argument("--exclude-cols", default=None,
                    help="x0,x1 (camera pixels): leave these columns out of the board fit, for a plane that "
                         "reaches into the fit rows")
    args = ap.parse_args()

    files = {os.path.basename(f)[5:-9]: f for f in glob.glob(os.path.join(args.folder, "eval_*_maps.npz"))}
    names = [n for n in LABELS if n in files] + sorted(n for n in files if n not in LABELS)
    ref = np.load(files[names[0]])
    gt, valid, N = ref["gt"], ref["valid"].astype(bool), ref["patterns"].shape[1]
    fit_valid = valid.copy()
    if args.exclude_cols:
        x0, x1 = map(int, args.exclude_cols.split(","))
        fit_valid[:, x0:x1] = False
    fit = board_surface(gt, fit_valid, fit_rows=args.fit_rows)
    off = valid & (np.abs(wrap(gt - fit, N)) > 4)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    m = cv2.morphologyEx(cv2.morphologyEx(off.astype(np.uint8), cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    n_lab, lab, st, _ = cv2.connectedComponentsWithStats(m)
    plane = np.isin(lab, 1 + np.nonzero(st[1:, cv2.CC_STAT_AREA] >= args.min_blob)[0])
    plane = cv2.erode(plane.astype(np.uint8), k).astype(bool) & valid   # stay away from the edges
    ys, xs = np.nonzero(plane)
    x, y = xs / gt.shape[1], ys / gt.shape[0]

    # how planar is the reference itself?
    pred_gt, _ = fit_homography_col(x, y, gt[plane])
    res_gt = gt[plane] - pred_gt
    results = {"ground_truth": {"label": "Ground truth (40 patterns)", "images": 40,
                                "median_abs": float(np.median(np.abs(res_gt))),
                                "rms_inliers": float(np.sqrt(np.mean(res_gt[np.abs(res_gt) < 5] ** 2))),
                                "within1": float((np.abs(res_gt) <= 1.5).mean()),
                                "gross": float((np.abs(res_gt) > 10).mean())}}
    maps = {"ground_truth": (np.abs(res_gt))}
    for n in names:
        r = np.load(files[n])
        d = r["decoded"][plane].astype(np.float64)
        # fit each method's own plane (no ground truth used), then measure scatter around it
        pred, _ = fit_homography_col(x, y, d)
        res = wrap(d - pred, N)
        label, n_img = LABELS.get(n, (n, r["patterns"].shape[0]))
        inl = np.abs(res) < 5
        results[n] = {"label": label, "images": n_img, "median_abs": float(np.median(np.abs(res))),
                      "rms_inliers": float(np.sqrt(np.mean(res[inl] ** 2))) if inl.any() else float("nan"),
                      "within1": float((np.abs(res) <= 1.5).mean()), "gross": float((np.abs(res) > 10).mean())}
        maps[n] = np.abs(res)

    json.dump({"plane_pixels": int(plane.sum()), "methods": results},
              open(os.path.join(args.folder, "plane_summary.json"), "w"), indent=1)
    rows = sorted(results.values(), key=lambda m: -m["within1"])
    lines = [f"Slanted plane ({int(plane.sum())} px): residual to each method's best-fit plane, projector columns.", "",
             "| Method | Images | Within 1 col of a plane | Gross (>10) | Median abs residual | RMS (inliers <5) |",
             "|---|---|---|---|---|---|"]
    for m in rows:
        lines.append(f"| {m['label']} | {m['images']} | {m['within1'] * 100:.1f}% | {m['gross'] * 100:.1f}% | "
                     f"{m['median_abs']:.2f} | {m['rms_inliers']:.2f} |")
    table = "\n".join(lines)
    open(os.path.join(args.folder, "plane_summary.md"), "w").write(table + "\n")
    print(table)

    order = ["ground_truth"] + sorted(names, key=lambda n: -results[n]["within1"])
    cols = 4
    rws = int(np.ceil(len(order) / cols))
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    fig, axes = plt.subplots(rws, cols, figsize=(4 * cols, 3.2 * rws))
    axes = axes.ravel()
    cmap = plt.get_cmap("magma").copy()
    cmap.set_bad("0.2")
    for ax, n in zip(axes, order):
        img = np.full(gt.shape, np.nan)
        img[plane] = maps[n]
        im = ax.imshow(img[y0:y1, x0:x1], cmap=cmap, vmin=0, vmax=5)
        mm = results[n]
        ax.set_title(f"{mm['label']}\n{mm['images']} images · {mm['within1'] * 100:.0f}% within 1 col", fontsize=9)
    for ax in axes:
        ax.axis("off")
    fig.colorbar(im, ax=axes.tolist(), shrink=0.6, extend="max", label="|distance from best-fit plane| (columns)")
    fig.suptitle("Slanted plane: how flat is each reconstruction?", fontsize=11)
    fig.savefig(os.path.join(args.folder, "plane_residuals.png"), dpi=150, bbox_inches="tight")


if __name__ == "__main__":
    main()
