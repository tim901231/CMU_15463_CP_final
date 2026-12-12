"""Turn a recorded training run into presentation visuals.

    python make_video.py runs/real_k4_eps0

Writes into <run>/viz/:
  optimization.mp4      one frame per snapshot: patterns, learning curves, captured
                        image, correspondence map and error map as training progresses
  frames/frame_XXXX.png the same frames as images (drop any into a slide)
  curves.png            loss + accuracy vs iteration
  pattern_evolution.png each pattern over iterations (cf. paper Fig. 6, middle)
  snapshots.png         patterns and error maps at a few iterations (cf. Fig. 6, bottom)
"""
import glob
import json
import os
import sys

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

GREEN, YELLOW, RED = (0.2, 0.75, 0.3), (1.0, 0.8, 0.1), (0.85, 0.2, 0.2)


def smooth(y, k=15):
    y = np.asarray(y, float)
    if len(y) < k:
        return y
    pad = np.pad(y, (k // 2, k - 1 - k // 2), mode="edge")
    return np.convolve(pad, np.ones(k) / k, mode="valid")


def error_rgb(snap):
    d, gt, valid = snap["d"].astype(float), snap["gt"], snap["valid"]
    N = snap["patterns"].shape[1]
    e = np.abs(np.remainder(d - gt + N / 2, N) - N / 2)
    rgb = np.zeros(d.shape + (3,))
    rgb[valid & (e <= 0.5)] = GREEN
    rgb[valid & (e > 0.5) & (e <= 1.5)] = YELLOW
    rgb[valid & (e > 1.5)] = RED
    return rgb


def correspondence(snap):
    """Decoded column in projector coordinates (undo the circular shift) so maps are comparable."""
    N = snap["patterns"].shape[1]
    d = np.remainder(snap["d"].astype(float) + int(snap["shift"]), N)
    return np.where(snap["valid"], d, np.nan), N


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else "runs/real_k4_eps0"
    out = os.path.join(run, "viz")
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)
    hist = json.load(open(os.path.join(run, "history.json")))
    snaps = sorted(glob.glob(os.path.join(run, "record", "snap_*.npz")))
    if not snaps:
        raise SystemExit("no snapshots in record/ (was the run made with --record-every?)")
    its = np.array([h["it"] for h in hist])
    loss = np.array([h["loss"] for h in hist])
    exact = np.array([h["exact"] for h in hist]) * 100
    full = [(h["it"], h["full_exact"] * 100, h["full_within1"] * 100) for h in hist if "full_exact" in h]
    fit, fex, fw1 = (np.array(v) for v in zip(*full)) if full else ([], [], [])
    K = np.load(snaps[0])["patterns"].shape[0]

    # ---- curves.png ------------------------------------------------------------------
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    ax[0].plot(its, loss, color="0.8", lw=0.8, label="per iteration")
    ax[0].plot(its, smooth(loss), color="C0", lw=2, label="smoothed")
    ax[0].set(xlabel="iteration", ylabel="expected penalty (Eq. 16)", title="optical SGD objective")
    ax[0].legend()
    ax[1].plot(fit, fex, "o-", color=GREEN, ms=3, label="exact column")
    ax[1].plot(fit, fw1, "o-", color=YELLOW, ms=3, label="within 1 column")
    ax[1].set(xlabel="iteration", ylabel="% of pixels (full frame)", ylim=(0, 100),
              title="correspondence accuracy")
    ax[1].legend(loc="lower right")
    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "curves.png"), dpi=200)
    plt.close(fig)

    # ---- pattern_evolution.png ---------------------------------------------------------
    ph = os.path.join(run, "record", "patterns_history.npy")
    if os.path.exists(ph):
        P = np.load(ph).astype(float)  # (iters, K, N)
        fig, ax = plt.subplots(K, 1, figsize=(10, 1.9 * K), sharex=True)
        for k in range(K):
            ax[k].imshow(P[:, k, :].T, aspect="auto", cmap="gray", vmin=0, vmax=1,
                         extent=[0, P.shape[0], P.shape[2], 0], interpolation="nearest")
            ax[k].set_ylabel(f"pattern {k + 1}\ncolumn")
        ax[-1].set_xlabel("iteration")
        ax[0].set_title("pattern evolution: each column of the image is the pattern at that iteration")
        fig.tight_layout()
        fig.savefig(os.path.join(out, "pattern_evolution.png"), dpi=200)
        plt.close(fig)

    # ---- frames + video ------------------------------------------------------------------
    W, H = 1600, 900
    vw = None
    for fi, path in enumerate(snaps):
        s = dict(np.load(path))
        it = int(s["it"])
        fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        gs = fig.add_gridspec(3, 3, height_ratios=[1, 1.15, 1.6], hspace=0.45, wspace=0.18)
        # patterns as stripes
        axp = fig.add_subplot(gs[0, :2])
        axp.imshow(np.repeat(s["patterns"], 12, axis=0), cmap="gray", vmin=0, vmax=1, aspect="auto",
                   interpolation="nearest")
        axp.set_yticks([6 + 12 * k for k in range(K)], [f"c{k + 1}" for k in range(K)])
        axp.set_xlabel("projector column")
        axp.set_title(f"{K} patterns (control vectors c1..c{K}) — iteration {it}", fontsize=13)
        # curves up to now
        axc = fig.add_subplot(gs[0:2, 2])
        m = its <= it
        axc.plot(its[m], smooth(loss)[m], color="C0", lw=2, label="loss (smoothed)")
        axc.set_xlim(0, its.max())
        axc.set_ylim(0, max(1.0, loss.max()))
        axc.set_xlabel("iteration")
        axc.set_ylabel("expected penalty")
        axc2 = axc.twinx()
        mf = fit <= it
        axc2.plot(fit[mf], fex[mf], "o-", color=GREEN, ms=3, label="exact %")
        axc2.plot(fit[mf], fw1[mf], "o-", color=YELLOW, ms=3, label="within 1 %")
        axc2.set_ylim(0, 100)
        axc2.set_ylabel("% pixels")
        h1, l1 = axc.get_legend_handles_labels()
        h2, l2 = axc2.get_legend_handles_labels()
        axc.legend(h1 + h2, l1 + l2, loc="center right", fontsize=9)
        axc.set_title("learning curves", fontsize=13)
        # pattern 1 history so far
        if os.path.exists(ph):
            axe = fig.add_subplot(gs[1, :2])
            axe.imshow(P[: it + 1, 0, :].T, cmap="gray", vmin=0, vmax=1, aspect="auto",
                       extent=[0, it + 1, P.shape[2], 0], interpolation="nearest")
            axe.set_xlim(0, P.shape[0])
            axe.set_xlabel("iteration")
            axe.set_ylabel("column")
            axe.set_title("evolution of pattern c1", fontsize=12)
        # bottom row: captured image, correspondence, errors
        e = error_rgb(s)
        valid = s["valid"]
        dd, N = correspondence(s)
        ex = (np.abs(np.remainder(s["d"] - s["gt"] + N / 2, N) - N / 2)[valid] <= 0.5).mean() * 100
        ax1 = fig.add_subplot(gs[2, 0])
        ax1.imshow(s["imgs"][0], cmap="gray", vmin=0, vmax=255)
        ax1.set_title("camera image under c1", fontsize=12)
        ax2 = fig.add_subplot(gs[2, 1])
        ax2.imshow(dd, cmap="jet", vmin=0, vmax=N)
        ax2.set_title("decoded projector column", fontsize=12)
        ax3 = fig.add_subplot(gs[2, 2])
        ax3.imshow(e)
        ax3.set_title(f"errors: {ex:.0f}% exact (green), yellow ±1, red wrong", fontsize=12)
        for a in (ax1, ax2, ax3):
            a.axis("off")
        fig.canvas.draw()
        frame = np.asarray(fig.canvas.buffer_rgba())[..., :3]
        plt.close(fig)
        frame = cv2.cvtColor(np.ascontiguousarray(frame), cv2.COLOR_RGB2BGR)
        cv2.imwrite(os.path.join(out, "frames", f"frame_{fi:04d}.png"), frame)
        if vw is None:
            for codec in ("avc1", "mp4v"):
                vw = cv2.VideoWriter(os.path.join(out, "optimization.mp4"), cv2.VideoWriter_fourcc(*codec),
                                     8, (frame.shape[1], frame.shape[0]))
                if vw.isOpened():
                    break
        vw.write(frame)
    for _ in range(16):  # hold the last frame for 2 s
        vw.write(frame)
    vw.release()

    # ---- snapshots.png (cf. paper Fig. 6 bottom) -------------------------------------------
    pick = [snaps[i] for i in np.unique(np.linspace(0, len(snaps) - 1, 4).round().astype(int))]
    fig, ax = plt.subplots(2, len(pick), figsize=(4 * len(pick), 5.2),
                           gridspec_kw={"height_ratios": [1, 2.2]})
    ax = np.atleast_2d(ax).reshape(2, -1)
    for j, path in enumerate(pick):
        s = dict(np.load(path))
        ax[0, j].imshow(np.repeat(s["patterns"], 10, axis=0), cmap="gray", vmin=0, vmax=1,
                        aspect="auto", interpolation="nearest")
        ax[0, j].set_title(f"iteration {int(s['it'])}")
        ax[0, j].axis("off")
        ax[1, j].imshow(error_rgb(s))
        ax[1, j].set_title(f"{float(s['full_exact']) * 100:.0f}% exact", fontsize=11)
        ax[1, j].axis("off")
    fig.suptitle("patterns (top) and correspondence errors (bottom: green exact, yellow ±1, red wrong)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "snapshots.png"), dpi=200)
    plt.close(fig)
    print(f"wrote {out}/: optimization.mp4 ({len(snaps)} frames), frames/, curves.png, "
          f"pattern_evolution.png, snapshots.png")


if __name__ == "__main__":
    main()
