"""Set up the real projector + camera rig and write setup.json.

    python check_setup.py                    # Nikon/Canon DSLR live view via gphoto2
    python check_setup.py --camera opencv    # a webcam instead

Steps:
  1. find the projector screen (works with extended or mirrored displays)
  2. live preview: projector shows white; adjust aim/focus/exposure, press SPACE
  3. measure projector->camera latency (sets the settle time)
  4. find where the projection lands in the camera image (crop) and choose
     the pattern resolution (col_scale)
  5. optional (--gt-test): measure ground truth twice and report repeatability
"""
import argparse
import json
import subprocess
import time

import cv2
import numpy as np

from osgd.system import GPhotoLiveView, OpenCVCamera, Projector, RealSystem

JXA = r'''ObjC.import("AppKit"); var s=$.NSScreen.screens; var out=[];
for (var i=0;i<s.count;i++){var sc=s.objectAtIndex(i); var f=sc.frame;
out.push({name: ObjC.unwrap(sc.localizedName), x:f.origin.x, y:f.origin.y, w:f.size.width,
h:f.size.height, scale: sc.backingScaleFactor});} JSON.stringify(out)'''


def list_screens():
    out = subprocess.run(["osascript", "-l", "JavaScript", "-e", JXA], capture_output=True, text=True)
    screens = json.loads(out.stdout)
    main_h = screens[0]["h"]
    for s in screens:  # Cocoa origin is bottom-left of the main screen; OpenCV wants top-left
        s["top"] = main_h - (s["y"] + s["h"])
    return screens


def pick_projector(screens, name=None):
    if name:
        for s in screens:
            if name.lower() in s["name"].lower():
                return s
        raise SystemExit(f"no screen matching '{name}': {[s['name'] for s in screens]}")
    external = [s for s in screens if "built-in" not in s["name"].lower() and s["name"] != "Color LCD"]
    return external[-1] if external else screens[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default="gphoto", choices=["gphoto", "opencv"])
    ap.add_argument("--cam-index", type=int, default=0)
    ap.add_argument("--screen", help="projector screen name (default: the external one)")
    ap.add_argument("--proj-width", type=int, help="projector pixels (default: screen size)")
    ap.add_argument("--proj-height", type=int)
    ap.add_argument("--col-scale", type=int, help="projector pixels per pattern column (default: auto)")
    ap.add_argument("--n-avg", type=int, default=1, help="camera frames averaged per capture")
    ap.add_argument("--no-preview", action="store_true", help="skip the interactive aim/focus preview")
    ap.add_argument("--gt-test", action="store_true", help="also test ground-truth repeatability")
    ap.add_argument("--out", default="setup.json")
    args = ap.parse_args()

    # ---- 1. screens --------------------------------------------------------------
    screens = list_screens()
    for s in screens:
        print(f"screen '{s['name']}': {s['w']:.0f}x{s['h']:.0f} at ({s['x']:.0f},{s['top']:.0f}), scale {s['scale']}")
    proj = pick_projector(screens, args.screen)
    mirrored = len(screens) == 1
    if mirrored:
        print("\nNOTE: displays are mirrored, so the patterns will also cover your laptop screen.\n"
              "That works, but 'Extended' mode (System Settings > Displays) is nicer.\n")
    pw = args.proj_width or int(proj["w"] * proj["scale"])
    ph = args.proj_height or int(proj["h"] * proj["scale"])
    print(f"using '{proj['name']}' as projector: {pw}x{ph} pixels")

    projector = Projector(pw, ph, proj["x"], proj["top"])
    camera = GPhotoLiveView() if args.camera == "gphoto" else OpenCVCamera(args.cam_index)

    # ---- 2. live preview under white ------------------------------------------------
    white = np.ones(pw, np.float32)
    black = np.zeros(pw, np.float32)
    projector.show(white)
    print("Preview: aim the camera at the board, focus manually, set exposure in M mode so the\n"
          "brightest board area is NOT clipped (red = clipped). Press SPACE (or 'q') when done.")
    prev = "osgd_camera_preview"
    if not args.no_preview:
        cv2.namedWindow(prev, cv2.WINDOW_NORMAL)
    if mirrored and not args.no_preview:
        cv2.resizeWindow(prev, 640, 424)
    while not args.no_preview:
        f = camera.grab()
        vis = cv2.cvtColor((f * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        clipped = f > 0.98
        vis[clipped] = (0, 0, 255)
        cv2.putText(vis, f"clipped {clipped.mean() * 100:.1f}%  max {f.max():.2f}  SPACE=continue",
                    (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1)
        cv2.imshow(prev, vis)
        cv2.setWindowProperty(prev, cv2.WND_PROP_TOPMOST, 1)
        k = cv2.waitKey(30) & 0xFF
        if k in (ord(" "), ord("q"), 13):
            break
    if not args.no_preview:
        cv2.destroyWindow(prev)
    projector.show(white)

    # ---- 3. latency ---------------------------------------------------------------
    def mean_after_switch(target_row, ref_lo, ref_hi, timeout=3.0):
        projector.show(target_row)
        t0 = time.time()
        while time.time() - t0 < timeout:
            m = camera.grab().mean()
            frac = (m - ref_lo) / max(ref_hi - ref_lo, 1e-6)
            if (target_row[0] > 0.5 and frac > 0.9) or (target_row[0] < 0.5 and frac < 0.1):
                return time.time() - t0
            time.sleep(0.01)
        return timeout

    projector.show(black); time.sleep(1.5); lo = np.mean([camera.grab().mean() for _ in range(5)])
    projector.show(white); time.sleep(1.5); hi = np.mean([camera.grab().mean() for _ in range(5)])
    print(f"mean camera level: black {lo:.3f}, white {hi:.3f}")
    if hi - lo < 0.05:
        raise SystemExit("camera barely sees the projector: aim it at the projection and raise exposure")
    lat = []
    for _ in range(4):
        lat.append(mean_after_switch(black, lo, hi)); time.sleep(0.3)
        lat.append(mean_after_switch(white, lo, hi)); time.sleep(0.3)
    settle = round(float(np.max(lat)) * 1.3 + 0.1, 2)
    print(f"latency per switch: {np.round(lat, 2)} s  ->  settle = {settle} s")

    # ---- 4. projection region + pattern resolution ----------------------------------
    projector.show(white); time.sleep(settle)
    W = np.mean([camera.grab() for _ in range(4)], 0)
    projector.show(black); time.sleep(settle)
    Bk = np.mean([camera.grab() for _ in range(4)], 0)
    diff = W - Bk
    mask = diff > max(0.08, 0.25 * np.percentile(diff, 99))
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
    ys, xs = np.where(mask)
    x0, x1 = int(np.percentile(xs, 0.5)), int(np.percentile(xs, 99.5))
    y0, y1 = int(np.percentile(ys, 0.5)), int(np.percentile(ys, 99.5))
    m = 4
    crop = [max(0, x0 - m), max(0, y0 - m), min(W.shape[1], x1 + m), min(W.shape[0], y1 + m)]
    lit_width = x1 - x0
    # about one camera pixel per pattern column (the decoder compares 1xp neighbourhoods
    # in both); the circular shifts let patterns span the whole projector anyway
    col_scale = args.col_scale or max(1, int(round(pw / max(lit_width, 1))))
    print(f"projection covers camera x {x0}..{x1}, y {y0}..{y1}  ->  crop {crop}")
    print(f"col_scale = {col_scale} projector px per column  ->  N = {pw // col_scale} pattern columns")
    vis = cv2.cvtColor((np.clip(diff / diff.max(), 0, 1) * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    cv2.rectangle(vis, (crop[0], crop[1]), (crop[2], crop[3]), (0, 255, 0), 1)
    cv2.imwrite("setup_white_minus_black.png", vis)
    projector.close()
    camera.close()

    cfg = dict(camera=args.camera, cam_index=args.cam_index, proj_width=pw, proj_height=ph,
               proj_x=proj["x"], proj_y=proj["top"], col_scale=col_scale, settle=settle,
               n_avg=args.n_avg, crop=crop, work_width=None)
    with open(args.out, "w") as f:
        json.dump(cfg, f, indent=1)
    print(f"wrote {args.out} and setup_white_minus_black.png")

    # ---- 5. ground-truth repeatability -------------------------------------------------
    if args.gt_test:
        from osgd.groundtruth import measure_ground_truth
        system = RealSystem(cfg)
        try:
            t = time.time()
            g1, v1, amp = measure_ground_truth(system)
            dt = time.time() - t
            g2, v2, _ = measure_ground_truth(system)
        finally:
            system.close()
        v = v1 & v2
        d = np.abs(g1 - g2)[v]
        print(f"ground truth: {v.mean() * 100:.1f}% valid, took {dt:.0f} s; repeatability "
              f"median {np.median(d):.3f}, 95% {np.percentile(d, 95):.3f} columns")
        print("(should be well below 0.5 columns; if not, average more frames (n_avg) or lower ISO)")
        # refine col_scale from the measured slope: aim for ~1 camera pixel per pattern column
        slope = np.nanmedian(np.abs(np.diff(np.where(v, g1, np.nan), axis=1)))  # columns per camera px
        best = max(1, int(round(cfg["col_scale"] * slope)))
        print(f"measured {slope:.2f} pattern columns per camera pixel")
        if best != cfg["col_scale"] and not args.col_scale:
            cfg["col_scale"] = best
            with open(args.out, "w") as f:
                json.dump(cfg, f, indent=1)
            print(f"-> col_scale updated to {best} (N = {pw // best}) in {args.out}")
        np.save("setup_gt.npy", np.where(v, g1, np.nan))
        cv2.imwrite("setup_gt.png", cv2.applyColorMap(
            (np.where(v, g1 / system.N, 0) * 255).astype(np.uint8), cv2.COLORMAP_JET))


if __name__ == "__main__":
    main()
