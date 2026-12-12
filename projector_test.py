"""Project a few test patterns and photograph each one (D3500 live view).

    python projector_test.py            # saves to captures/test_<time>/
"""
import os
import sys
import time

import cv2
import numpy as np

from check_setup import list_screens, pick_projector
from osgd.system import GPhotoLiveView, Projector


def main():
    settle = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    proj = pick_projector(list_screens())
    W, H = int(proj["w"] * proj["scale"]), int(proj["h"] * proj["scale"])
    out = os.path.join("captures", time.strftime("test_%Y%m%d_%H%M%S"))
    os.makedirs(out, exist_ok=True)

    x = np.arange(W)
    rng = np.random.default_rng(0)
    patterns = {
        "black": np.zeros(W),
        "white": np.ones(W),
        "gray50": np.full(W, 0.5),
        "stripes_64px": ((x // 32) % 2).astype(float),
        "stripes_8px": ((x // 4) % 2).astype(float),
        "sinusoid_period128": 0.5 + 0.5 * np.cos(2 * np.pi * x / 128),
        "ramp": x / (W - 1),
        "random_cols_6px": np.repeat(rng.uniform(0, 1, W // 6 + 1), 6)[:W],
    }

    projector = Projector(W, H, proj["x"], proj["top"])
    cam = GPhotoLiveView()
    try:
        for name, row in patterns.items():
            projector.show(row.astype(np.float32))
            time.sleep(settle)
            cam.flush(2)
            frames = []
            for _ in range(3):
                frames.append(cam.grab())
                time.sleep(0.05)
            img = np.mean(frames, 0)
            cv2.imwrite(os.path.join(out, f"{name}.png"), (img * 255).astype(np.uint8))
            print(f"{name:20s} mean {img.mean():.3f}  min {img.min():.3f}  max {img.max():.3f}  "
                  f"clipped {(img > 0.98).mean() * 100:.1f}%", flush=True)
        # latency: black -> white, time until camera mean crosses halfway
        lo = cv2.imread(os.path.join(out, "black.png"), 0).mean() / 255
        hi = cv2.imread(os.path.join(out, "white.png"), 0).mean() / 255
        lats = []
        for _ in range(3):
            projector.show(np.zeros(W, np.float32)); time.sleep(settle)
            projector.show(np.ones(W, np.float32)); t0 = time.time()
            while time.time() - t0 < 3:
                if cam.grab().mean() > lo + 0.5 * (hi - lo):
                    break
                time.sleep(0.01)
            lats.append(time.time() - t0)
        print("black->white latency (s):", np.round(lats, 3))
    finally:
        projector.show(np.zeros(W, np.float32))
        cam.close()
        projector.close()
    print("saved to", out)


if __name__ == "__main__":
    main()
