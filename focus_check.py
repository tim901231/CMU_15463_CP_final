"""Live focus helper: projects the same pattern as exp2's first snapshot and prints a
sharpness score (variance of the Laplacian) you maximise by turning the focus ring.

    .venv/bin/python focus_check.py                  # runs until Ctrl-C or 'q' in the window
    .venv/bin/python focus_check.py --seconds 5      # just measure for 5 s and exit

The reference snapshot (sharp, before the camera power-cycle) scores ~440.
"""
import argparse
import time

import cv2
import numpy as np

from osgd.system import RealSystem, load_setup

REF = "runs/exp2_iso400_avg2_crashed/record/snap_00000.npz"


def sharpness(img01):
    u8 = np.clip(img01 * 255 + 0.5, 0, 255).astype(np.uint8)
    return cv2.Laplacian(u8, cv2.CV_64F).var(), u8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", default="setup.json")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long (0 = until q)")
    args = ap.parse_args()

    ref = np.load(REF)
    pattern = np.roll(ref["patterns"][0], int(ref["shift"]))
    ref_score = cv2.Laplacian(ref["imgs"][0], cv2.CV_64F).var()

    system = RealSystem(load_setup(args.setup))
    system.projector.show(system.to_projector_row(pattern))
    time.sleep(0.5)
    best, t0 = 0.0, time.time()
    try:
        while True:
            img = system.postprocess(system.camera.grab())
            s, u8 = sharpness(img)
            best = max(best, s)
            print(f"sharpness {s:7.1f}   best {best:7.1f}   (reference {ref_score:.0f})", flush=True)
            h, w = u8.shape
            zoom = cv2.resize(u8[h // 3: 2 * h // 3, w // 3: 2 * w // 3], (w, h), interpolation=cv2.INTER_NEAREST)
            view = cv2.cvtColor(np.hstack([u8, zoom]), cv2.COLOR_GRAY2BGR)
            col = (0, 255, 0) if s > 0.8 * ref_score else (0, 0, 255)
            cv2.putText(view, f"sharpness {s:.0f}  best {best:.0f}  target ~{ref_score:.0f}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2)
            cv2.imshow("focus (q to quit)", view)
            if (cv2.waitKey(1) & 0xFF) == ord("q"):
                break
            if args.seconds and time.time() - t0 > args.seconds:
                break
    except KeyboardInterrupt:
        pass
    finally:
        system.close()


if __name__ == "__main__":
    main()
