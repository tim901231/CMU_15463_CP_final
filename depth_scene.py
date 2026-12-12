"""Relative depth (no calibration) from saved correspondence maps.

    .venv/bin/python depth_scene.py results/scene1_hat

The board is flat, so its projector column is a smooth function of the camera pixel (fitted as in
analyze_scene.py, on rows above the objects). Anything in front of the board shifts the observed
column away from that surface. That shift (in projector columns) is a disparity relative to the
board plane: 0 on the board, larger the further a point sticks out. For small depths it is roughly
proportional to the distance in front of the board. Without calibration the units stay "projector
columns".

Writes depth_relative.png (overview figure), depth_closeup.png (object with its own colour range),
depth_gt.png / depth_<method>.png (colour maps) and depth_3d.png / depth_3d_side.png (3D surface).
"""
import argparse
import glob
import os

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analyze_scene import board_surface


def wrap(a, N):
    return (a + N / 2) % N - N / 2


def colorize(disp, valid, vmax):
    v = np.clip(disp / vmax, 0, 1)
    rgb = (plt.get_cmap("turbo")(v)[..., :3] * 255).astype(np.uint8)
    rgb[~valid] = 0
    return rgb


def clean(disp, valid, ksize=5, max_disp=None):
    """Median-filter a decoded disparity map and drop impossible values (decoding outliers)."""
    d = disp.copy()
    ok = valid.copy()
    if max_disp is not None:
        ok &= (d > -0.15 * max_disp) & (d < 1.3 * max_disp)
    d[~ok] = np.nan
    pad = ksize // 2
    P = np.pad(d, pad, mode="constant", constant_values=np.nan)
    win = np.lib.stride_tricks.sliding_window_view(P, (ksize, ksize))
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore", RuntimeWarning)
    med = np.nanmedian(win.reshape(*d.shape, -1), axis=-1)
    good = valid & np.isfinite(med) & (np.sum(np.isfinite(win.reshape(*d.shape, -1)), -1) >= ksize * ksize // 2)
    return np.nan_to_num(med), good


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--fit-rows", type=float, default=0.55)
    ap.add_argument("--min-blob", type=int, default=1500, help="smallest object blob kept (pixels)")
    ap.add_argument("--methods", nargs="*", default=["exp2_iso400_avg2_best", "baseline_random_K4_p3",
                                                     "baseline_mps_K4_p3_period32"])
    args = ap.parse_args()

    files = {os.path.basename(f)[5:-9]: f for f in glob.glob(os.path.join(args.folder, "eval_*_maps.npz"))}
    ref = np.load(files[args.methods[0]])
    gt, valid, N = ref["gt"], ref["valid"].astype(bool), ref["patterns"].shape[1]
    white = ref["white"]
    fit = board_surface(gt, valid, fit_rows=args.fit_rows)

    disp_gt = wrap(gt - fit, N)
    # sign: make "towards the camera" positive (the object's median disparity is positive)
    obj = valid & (np.abs(disp_gt) > 4)
    sign = np.sign(np.median(disp_gt[obj])) if obj.any() else 1.0
    disp_gt *= sign
    vmax = float(np.percentile(disp_gt[obj], 99)) if obj.any() else 10.0
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    obj_clean = cv2.morphologyEx(cv2.morphologyEx(obj.astype(np.uint8), cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k) > 0
    n_lab, lab, stats, _ = cv2.connectedComponentsWithStats(obj_clean.astype(np.uint8))
    if n_lab > 1:  # keep the largest blob (the object), drop stray specks
        obj_clean = np.isin(lab, 1 + np.nonzero(stats[1:, cv2.CC_STAT_AREA] >= args.min_blob)[0])
    print(f"object disparity: median {np.median(disp_gt[obj]):.1f}, 99th pct {vmax:.1f} projector columns; "
          f"board residual median {np.median(np.abs(disp_gt[valid & ~obj])):.2f}")

    maps = {"ground truth (phase shifting, 40 patterns)": (disp_gt, valid)}
    for m in args.methods:
        r = np.load(files[m])
        d = sign * wrap(r["decoded"] - fit, N)
        maps[f"{m} (4 images), raw"] = (d, valid)
        if m == args.methods[0]:
            maps[f"{m} (4 images), 5x5 median"] = clean(d, valid, 5, vmax)

    for name, (d, v) in maps.items():
        tag = "gt" if name.startswith("ground") else name.split(" ")[0] + ("_median" if "median" in name else "")
        cv2.imwrite(os.path.join(args.folder, f"depth_{tag}.png"), colorize(d, v, vmax)[..., ::-1])

    n = len(maps) + 1
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 3.8 * rows))
    axes = axes.ravel()
    axes[0].imshow(np.clip(white, 0, 1), cmap="gray")
    axes[0].set_title("scene (white illumination)")
    for ax, (name, (d, v)) in zip(axes[1:], maps.items()):
        im = ax.imshow(colorize(d, v, vmax))
        ax.set_title(name, fontsize=9)
    for ax in axes:
        ax.axis("off")
    sm = plt.cm.ScalarMappable(cmap="turbo", norm=plt.Normalize(0, vmax))
    fig.colorbar(sm, ax=axes.tolist(), shrink=0.6, label="relative depth in front of the board\n(disparity, projector columns)")
    fig.suptitle("Relative depth without calibration (black: no ground truth / shadow)", fontsize=11)
    fig.savefig(os.path.join(args.folder, "depth_relative.png"), dpi=150, bbox_inches="tight")

    # close-up of the object with its own colour range, so the curvature shows
    ys, xs = np.nonzero(obj_clean)
    y0, y1 = max(ys.min() - 15, 0), min(ys.max() + 15, gt.shape[0])
    x0, x1 = max(xs.min() - 25, 0), min(xs.max() + 25, gt.shape[1])
    lo, hi = np.percentile(disp_gt[obj_clean], [2, 98])
    crops = [("ground truth (40 patterns)", disp_gt, valid)]
    m0 = args.methods[0]
    dm, vm = maps[f"{m0} (4 images), 5x5 median"]
    crops.append((f"{m0} (4 images), 5x5 median", dm, vm))
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    axes[0].imshow(np.clip(white[y0:y1, x0:x1], 0, 1), cmap="gray")
    axes[0].set_title("object (white illumination)")
    for ax, (name, d, v) in zip(axes[1:], crops):
        show = np.where(v & obj_clean, d, np.nan)[y0:y1, x0:x1]
        im = ax.imshow(show, cmap="turbo", vmin=lo, vmax=hi)
        ax.set_title(name, fontsize=10)
    for ax in axes:
        ax.axis("off")
    fig.colorbar(im, ax=axes.tolist(), shrink=0.8, label="relative depth (projector columns)")
    fig.suptitle("Object close-up: colour range stretched to the object only", fontsize=11)
    fig.savefig(os.path.join(args.folder, "depth_closeup.png"), dpi=150, bbox_inches="tight")

    # 3D surface of the ground-truth depth: the object and a margin of board around it
    Z = np.where(valid, disp_gt, np.nan)[y0:y1, x0:x1]
    Zs, good = clean(np.nan_to_num(Z), np.isfinite(Z), 3, vmax)
    Zs = np.where(good, Zs, np.nan)[::2, ::2]
    Y, X = np.mgrid[y0:y1:2, x0:x1:2]
    shade = np.clip(white[y0:y1:2, x0:x1:2], 0, 1)
    colors = plt.get_cmap("turbo")(np.clip((np.nan_to_num(Zs) - 0) / vmax, 0, 1))
    colors[..., :3] *= (0.55 + 0.45 * shade[..., None])
    for name, (elev, azim) in {"depth_3d.png": (18, -58), "depth_3d_side.png": (8, -15)}.items():
        fig = plt.figure(figsize=(9, 6.5))
        ax = fig.add_subplot(projection="3d")
        ax.plot_surface(X, -Zs, -Y, facecolors=colors, rstride=1, cstride=1, linewidth=0, antialiased=False, shade=False)
        ax.set_xlabel("camera x (px)")
        ax.set_ylabel("towards camera (proj. columns)")
        ax.set_zlabel("camera y (px)")
        ax.view_init(elev=elev, azim=azim)
        ax.set_box_aspect((x1 - x0, 1.2 * (y1 - y0) * 0.6, y1 - y0))
        ax.set_title("Relative depth (ground-truth correspondences), no calibration")
        fig.savefig(os.path.join(args.folder, name), dpi=150, bbox_inches="tight")
        plt.close(fig)

if __name__ == "__main__":
    main()
