"""Compare the relative depth of every method on the object (and board) of an unseen scene.

    .venv/bin/python compare_depth.py results/scene1_hat

Uses the eval_*_maps.npz files from `evaluate.py --save-maps`. Relative depth = decoded projector
column minus the fitted board surface (see depth_scene.py), so a method's depth error equals its
correspondence error, in projector columns. All methods share one object mask and one board surface.
Writes depth_comparison.json, depth_comparison.md (table) and depth_comparison.png (cap close-ups).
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
from osgd.groundtruth import default_periods

LABELS = {  # name stem -> (label, images projected)
    "exp3_objects_best": ("Learned (exp3, objects), ZNCC3", 4),
    "exp2_iso400_avg2_best": ("Learned (exp2), ZNCC3", 4),
    "exp1_iso200_lr0.02_best": ("Learned (exp1), ZNCC3", 4),
    "baseline_random_K4_p3": ("Random, ZNCC3", 4),
    "baseline_mps_K4_p3_period32": ("MPS period 32, ZNCC3", 4),
    "baseline_mps_K4_p3_period16": ("MPS period 16, ZNCC3", 4),
    "baseline_sin_K4_p3": ("4-step phase shift, ZNCC3", 4),
    "baseline_gray_K4": ("Gray code 4 bit", 4 + 2),
    "baseline_gray_K7": ("Gray code 7 bit", 7 + 2),
    "baseline_gray_K10": ("Gray code 10 bit", 10 + 2),
}


def wrap(a, N):
    return (a + N / 2) % N - N / 2


def stats(err):
    return {"median": float(np.median(err)), "mean": float(err.mean()),
            "within1": float((err <= 1.5).mean()), "within2": float((err <= 2.5).mean()),
            "within5": float((err <= 5.5).mean()), "gross": float((err > 10).mean()), "pixels": int(err.size)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--fit-rows", type=float, default=0.55)
    ap.add_argument("--min-blob", type=int, default=1500, help="smallest object blob kept (pixels)")
    args = ap.parse_args()

    files = {os.path.basename(f)[5:-9]: f for f in glob.glob(os.path.join(args.folder, "eval_*_maps.npz"))}
    names = [n for n in LABELS if n in files] + sorted(n for n in files if n not in LABELS)
    ref = np.load(files[names[0]])
    gt, valid, N = ref["gt"], ref["valid"].astype(bool), ref["patterns"].shape[1]
    fit = board_surface(gt, valid, fit_rows=args.fit_rows)
    disp_gt = wrap(gt - fit, N)
    sign = 1.0
    obj = valid & (np.abs(disp_gt) > 4)
    if obj.any():
        sign = np.sign(np.median(disp_gt[obj]))
    disp_gt *= sign
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    obj = cv2.morphologyEx(cv2.morphologyEx(obj.astype(np.uint8), cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k) > 0
    n_lab, lab, st, _ = cv2.connectedComponentsWithStats(obj.astype(np.uint8))
    keep = 1 + np.nonzero(st[1:, cv2.CC_STAT_AREA] >= args.min_blob)[0]  # every object, no specks
    obj = np.isin(lab, keep) & valid
    board = valid & ~cv2.dilate(obj.astype(np.uint8), k, iterations=2).astype(bool)

    n_gt = len(default_periods(N)) * 8
    results, depths = {}, {}
    for n in names:
        r = np.load(files[n])
        v = r["valid"].astype(bool)
        d = sign * wrap(r["decoded"] - fit, N)
        err = np.abs(wrap(r["decoded"] - r["gt"], N))  # depth error == correspondence error
        label, n_img = LABELS.get(n, (n, r["patterns"].shape[0]))
        results[n] = {"label": label, "images": n_img,
                      "object": stats(err[v & obj]), "board": stats(err[v & board])}
        depths[n] = (d, v)

    with open(os.path.join(args.folder, "depth_comparison.json"), "w") as f:
        json.dump({"units": "projector columns", "gt_patterns": n_gt, "methods": results}, f, indent=1)

    rows = sorted(results.values(), key=lambda m: -m["object"]["within2"])
    lines = [f"Depth error on the object ({rows[0]['object']['pixels']} px) and board; units: projector columns. "
             f"Reference: phase shifting with {n_gt} patterns.", "",
             "| Method | Images | Object: median error | ≤1 | ≤2 | ≤5 | >10 (gross) | Board: median | Board ≤1 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for m in rows:
        o, b = m["object"], m["board"]
        lines.append(f"| {m['label']} | {m['images']} | {o['median']:.1f} | {o['within1'] * 100:.1f}% | "
                     f"{o['within2'] * 100:.1f}% | {o['within5'] * 100:.1f}% | {o['gross'] * 100:.1f}% | "
                     f"{b['median']:.1f} | {b['within1'] * 100:.1f}% |")
    table = "\n".join(lines)
    open(os.path.join(args.folder, "depth_comparison.md"), "w").write(table + "\n")
    print(table)

    # close-ups of the object, all on one colour scale
    ys, xs = np.nonzero(obj)
    y0, y1 = max(ys.min() - 15, 0), min(ys.max() + 15, gt.shape[0])
    x0, x1 = max(xs.min() - 25, 0), min(xs.max() + 25, gt.shape[1])
    lo, hi = np.percentile(disp_gt[obj], [2, 98])
    lo -= 10
    hi += 5
    panels = [("Ground truth", f"{n_gt} patterns", disp_gt, valid)]
    for n in sorted(names, key=lambda n: -results[n]["object"]["within2"]):
        d, v = depths[n]
        o = results[n]["object"]
        panels.append((results[n]["label"], f"{results[n]['images']} images · median err {o['median']:.1f} · "
                       f"≤2: {o['within2'] * 100:.0f}%", d, v))
    cols = 4
    rows_n = int(np.ceil(len(panels) / cols))
    fig, axes = plt.subplots(rows_n, cols, figsize=(4.2 * cols, 3.3 * rows_n))
    axes = axes.ravel()
    cmap = plt.get_cmap("turbo").copy()
    cmap.set_bad("black")
    cmap.set_over("white")      # impossible depths (gross decoding errors) stand out
    cmap.set_under("0.35")      # at or near the board plane
    for ax, (title, sub, d, v) in zip(axes, panels):
        show = np.where(v, d, np.nan)[y0:y1, x0:x1]
        im = ax.imshow(show, cmap=cmap, vmin=lo, vmax=hi)
        ax.contour(obj[y0:y1, x0:x1], levels=[0.5], colors="w", linewidths=0.6)
        ax.set_title(f"{title}\n{sub}", fontsize=9)
    for ax in axes:
        ax.axis("off")
    fig.colorbar(im, ax=axes.tolist(), shrink=0.6, extend="both",
                 label="relative depth (projector columns)\nwhite: beyond the objects' depth range · grey: at/behind the board")
    fig.suptitle("Relative depth of the objects, every method on the same colour scale (raw decodes, no filtering)",
                 fontsize=11)
    fig.savefig(os.path.join(args.folder, "depth_comparison.png"), dpi=150, bbox_inches="tight")


if __name__ == "__main__":
    main()
