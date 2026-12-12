"""Rotating 3D point-cloud video of a scene's relative depth (for slides and the project video).

    .venv/bin/python make_3d_view.py results/scene2_cups
    .venv/bin/python make_3d_view.py results/scene1_hat --method exp2_iso400_avg2_best

Left: ground truth (40 phase-shifting patterns). Right: the chosen method decoded from its own
images (default: the learned exp2 patterns, 4 images), lightly cleaned with a 5x5 median filter.
Depth = projector column minus the fitted board surface (no calibration, see depth_scene.py).
Points are coloured by depth and shaded by the scene's brightness under white light.
Writes 3d_<method>.mp4 and 3d_<method>_still.png into the folder.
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
from depth_scene import clean, wrap


NICE = {"exp2_iso400_avg2_best": "Learned patterns", "exp1_iso200_lr0.02_best": "Learned patterns (exp1)",
        "exp3_objects_best": "Learned patterns (exp3)", "baseline_random_K4_p3": "Random patterns",
        "baseline_gray_K10": "Gray code"}


def object_crop(disp, valid, margin=(30, 40)):
    obj = valid & (disp > 4)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    obj = cv2.morphologyEx(cv2.morphologyEx(obj.astype(np.uint8), cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k) > 0
    ys, xs = np.nonzero(obj)
    H, W = disp.shape
    return (max(ys.min() - margin[0], 0), min(ys.max() + 10, H), max(xs.min() - margin[1], 0),
            min(xs.max() + margin[1], W))


def cloud(disp, ok, white, box, step=1):
    y0, y1, x0, x1 = box
    Y, X = np.mgrid[y0:y1:step, x0:x1:step]
    D = disp[y0:y1:step, x0:x1:step]
    m = ok[y0:y1:step, x0:x1:step]
    g = np.clip(white[y0:y1:step, x0:x1:step], 0, 1)
    return X[m], Y[m], D[m], g[m]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--method", default="exp2_iso400_avg2_best")
    ap.add_argument("--fit-rows", type=float, default=0.55)
    ap.add_argument("--frames", type=int, default=90)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--depth-scale", type=float, default=1.5, help="visual exaggeration of the depth axis")
    args = ap.parse_args()

    files = {os.path.basename(f)[5:-9]: f for f in glob.glob(os.path.join(args.folder, "eval_*_maps.npz"))}
    r = np.load(files[args.method])
    gt, valid, N, white = r["gt"], r["valid"].astype(bool), r["patterns"].shape[1], r["white"]
    fit = board_surface(gt, valid, fit_rows=args.fit_rows)
    d_gt = wrap(gt - fit, N)
    s = np.sign(np.median(d_gt[valid & (np.abs(d_gt) > 4)]))
    d_gt *= s
    vmax = float(np.percentile(d_gt[valid & (d_gt > 4)], 99))
    d_m, ok_m = clean(s * wrap(r["decoded"] - fit, N), valid, 5, vmax)
    ok_gt = valid & (d_gt > -0.15 * vmax) & (d_gt < 1.3 * vmax)
    box = object_crop(d_gt, valid)

    clouds = [("Ground truth (40 patterns)", cloud(d_gt, ok_gt, white, box)),
              (NICE.get(args.method, args.method) + f" ({r['patterns'].shape[0]} images)", cloud(d_m, ok_m, white, box))]
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor("black")
    axes = []
    for i, (title, (X, Y, D, G)) in enumerate(clouds):
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        ax.set_facecolor("black")
        o = np.argsort(D)                          # board first, nearest points last (drawn on top)
        X, Y, D, G = X[o], Y[o], D[o], G[o]
        col = plt.get_cmap("turbo")(np.clip(D / vmax, 0, 1))
        col[:, :3] *= (0.35 + 0.65 * G)[:, None]   # depth colour, shaded by the scene's brightness
        ax.scatter(X, -D * args.depth_scale, -Y, c=col, s=3.0, marker="s", linewidths=0, depthshade=False)
        ax.set_title(title, color="white", fontsize=14)
        ax.set_axis_off()
        w, h = box[3] - box[2], box[1] - box[0]
        ax.set_box_aspect((w, vmax * args.depth_scale * 1.1, h), zoom=1.3)
        ax.set_xlim(box[2], box[3]); ax.set_zlim(-box[1], -box[0]); ax.set_ylim(-vmax * args.depth_scale * 1.1, 5)
        axes.append(ax)
    fig.text(0.5, 0.04, "relative depth, no calibration · colour = depth (blue: board, red: closest), shaded by scene brightness",
             color="0.7", ha="center", fontsize=11)
    fig.subplots_adjust(left=0, right=1, top=0.93, bottom=0.06, wspace=0)

    out = os.path.join(args.folder, f"3d_{args.method}.mp4")
    vw = None
    for f in range(args.frames):
        t = 2 * np.pi * f / args.frames
        azim = -90 + 35 * np.sin(t)          # swing left-right around the front view
        elev = 12 + 10 * np.sin(2 * t) ** 2
        for ax in axes:
            ax.view_init(elev=elev, azim=azim)
        fig.canvas.draw()
        img = np.asarray(fig.canvas.buffer_rgba())[..., :3]
        if f == args.frames // 4:
            cv2.imwrite(os.path.join(args.folder, f"3d_{args.method}_still.png"), img[..., ::-1])
        if vw is None:
            for codec in ("avc1", "mp4v"):
                vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*codec), args.fps, (img.shape[1], img.shape[0]))
                if vw.isOpened():
                    break
        vw.write(np.ascontiguousarray(img[..., ::-1]))
    vw.release()
    print("wrote", out)


if __name__ == "__main__":
    main()
