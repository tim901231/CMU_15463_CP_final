"""Export the results into small files for the project website (docs/).

    .venv/bin/python web_export.py

Needs the raw per-method maps (results/scene*/eval_*_maps.npz), which are not in the git repository
because of their size. Writes:
  docs/data/scenes.json              list of scenes, methods and accuracy numbers
  docs/data/<scene>/intensity.bin    uint8 white-light image, downsampled
  docs/data/<scene>/<method>.bin     int16 relative depth x 8 (-32768 = no point)
  docs/data/training.json            training curves of exp1/exp2/exp3
  docs/img/...                       scene photos, depth comparisons, training frames (JPEG)
"""
import json
import os

import cv2
import numpy as np

from analyze_scene import board_surface
from depth_scene import wrap

OUT = "docs"
STEP = 2            # keep every 2nd pixel in x and y (640x424 -> 320x212)
N = 960
DMIN, DMAX = -40, 160   # relative-depth range kept for the point clouds (projector columns)

METHODS = [  # (file stem, short key, label, images)
    ("exp2_iso400_avg2_best", "exp2", "Learned (exp2)", 4),
    ("exp3_objects_best", "exp3", "Learned (exp3, trained with objects)", 4),
    ("exp1_iso200_lr0.02_best", "exp1", "Learned (exp1)", 4),
    ("baseline_random_K4_p3", "random", "Random patterns", 4),
    ("baseline_mps_K4_p3_period32", "mps32", "Micro phase shifting, period 32", 4),
    ("baseline_sin_K4_p3", "sin", "4-step phase shifting", 4),
    ("baseline_gray_K4", "gray4", "Gray code, 4 bit", 6),
    ("baseline_gray_K7", "gray7", "Gray code, 7 bit", 9),
    ("baseline_gray_K10", "gray10", "Gray code, 10 bit", 12),
]

# Accuracy on the object pixels (% within 1 projector column of the ground truth), as in the report (Table 3/4).
WITHIN1 = {
    "scene1_hat":        dict(exp2=48.6, exp1=47.4, random=46.8, mps32=38.8, sin=5.3, gray4=4.5, gray7=39.7, gray10=78.3),
    "scene2_cups":       dict(exp2=68.4, exp1=57.4, random=51.7, mps32=25.8, sin=3.2, gray4=4.3, gray7=40.7, gray10=88.9),
    "scene3_figures":    dict(exp2=52.6, exp3=52.2, exp1=49.6, random=37.4, mps32=33.7, sin=6.2, gray4=5.2, gray7=40.6, gray10=89.2),
    "scene4_cups_again": dict(exp2=69.5, exp3=70.2, exp1=62.7, random=56.2, mps32=25.8, sin=3.6, gray4=5.0, gray7=39.7, gray10=87.4),
    "scene5_dark_hat":   dict(exp2=34.9, exp3=35.9, exp1=37.8, random=19.6, mps32=13.0, sin=6.7, gray4=4.8, gray7=26.7, gray10=93.0),
    "scene6_plane":      dict(exp2=95.8, exp3=94.5, exp1=93.7, random=74.8, mps32=31.5, sin=25.6, gray4=6.0, gray7=40.4, gray10=99.5),
    "scene7_plane_defocus": dict(exp2=49.9, exp3=55.0, exp1=36.2, random=38.3, mps32=33.7, sin=28.4, gray7=39.7, gray10=89.3),
}
SCENES = [  # folder, title, description, photo, board-fit options
    ("scene1_hat", "Cap", "A baseball cap with a printed logo.", "object_mask.png", {}),
    ("scene2_cups", "Three mugs", "Three bright mugs with handles.", "object_mask.png", {}),
    ("scene3_figures", "Figures", "Four small anime figures; the two dark ones reflect almost no light.",
     "object_mask.png", {}),
    ("scene4_cups_again", "Mugs, re-placed", "The same mugs in a new arrangement, to check that results repeat.",
     "object_mask.png", {}),
    ("scene5_dark_hat", "Dark hat", "A very dark hat: hard for every 4-image code. Scored only where the "
     "ground truth works (17% of the hat).", "scene_white.png", {}),
    ("scene6_plane", "Slanted plane", "Plain grey cardboard leaning against the board.", "plane_mask.png",
     {"exclude": (150, 360)}),
    ("scene7_plane_defocus", "Plane, projector defocused", "Same plane, projector focus ring turned until "
     "4-pixel stripes vanished. Patterns were not re-trained.", "scene_white.png", {"exclude": (150, 360)}),
]


def jpg(src, dst, width=None, quality=85):
    im = cv2.imread(src)
    if width and im.shape[1] > width:
        im = cv2.resize(im, (width, round(im.shape[0] * width / im.shape[1])), interpolation=cv2.INTER_AREA)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    cv2.imwrite(dst, im, [cv2.IMWRITE_JPEG_QUALITY, quality])


def export_scene(folder, opts):
    d = os.path.join("results", folder)
    ref = np.load(os.path.join(d, "eval_exp2_iso400_avg2_best_maps.npz"))
    gt, valid = ref["gt"], ref["valid"].astype(bool)
    fit_valid = valid.copy()
    if "exclude" in opts:
        x0, x1 = opts["exclude"]
        fit_valid[:, x0:x1] = False
    fit = board_surface(gt, fit_valid, fit_rows=0.55)
    out = os.path.join(OUT, "data", folder)
    os.makedirs(out, exist_ok=True)
    white = ref["white"][::STEP, ::STEP]
    (np.clip(white * 255, 0, 255).astype(np.uint8)).tofile(os.path.join(out, "intensity.bin"))

    def save(key, col, ok):
        disp = wrap(col - fit, N)
        ok = ok & (disp >= DMIN) & (disp <= DMAX)
        q = np.where(ok, np.round(disp * 8), -32768).astype(np.int16)[::STEP, ::STEP]
        q.tofile(os.path.join(out, key + ".bin"))
        return float((q != -32768).mean())

    methods = [{"key": "gt", "label": "Ground truth (phase shifting)", "images": 40, "coverage": save("gt", gt, valid)}]
    for stem, key, label, n_img in METHODS:
        f = os.path.join(d, f"eval_{stem}_maps.npz")
        if not os.path.exists(f):
            continue
        m = np.load(f)
        methods.append({"key": key, "label": label, "images": n_img,
                        "coverage": save(key, m["decoded"], np.ones_like(valid)),
                        "within1": WITHIN1[folder].get(key)})
    h, w = white.shape
    return {"width": w, "height": h, "step": STEP, "depth_scale": 8, "methods": methods}


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    scenes = []
    for folder, title, desc, photo, opts in SCENES:
        info = export_scene(folder, opts)
        jpg(os.path.join("results", folder, photo), os.path.join(OUT, "img", folder, "photo.jpg"))
        dc = os.path.join("results", folder, "depth_comparison.png")
        if os.path.exists(dc):
            jpg(dc, os.path.join(OUT, "img", folder, "depth_comparison.jpg"), width=1600)
        scenes.append(dict(id=folder, title=title, description=desc, has_depth_comparison=os.path.exists(dc), **info))
        print("exported", folder)
    json.dump({"scenes": scenes}, open(os.path.join(OUT, "data", "scenes.json"), "w"), indent=1)

    runs = {"exp1": ("results/exp1_iso200_lr0.02", "exp1: ISO 200, 1 frame, lr halved every 350 iterations"),
            "exp2": ("results/exp2_iso400_avg2", "exp2: ISO 400, 2 frames averaged, constant lr"),
            "exp3": ("results/exp3_objects", "exp3: like exp2, trained with objects in the scene")}
    training = {}
    for key, (d, desc) in runs.items():
        hist = json.load(open(os.path.join(d, "history.json")))
        frames = sorted(os.listdir(os.path.join(d, "viz", "frames")))
        for i, f in enumerate(frames):
            jpg(os.path.join(d, "viz", "frames", f), os.path.join(OUT, "img", "train", key, f"{i:03d}.jpg"),
                width=1200, quality=80)
        training[key] = {
            "description": desc, "frames": len(frames),
            "it": [e["it"] for e in hist],
            "exact": [round(100 * e["exact"], 1) for e in hist],
            "full_it": [e["it"] for e in hist if "full_exact" in e],
            "full_exact": [round(100 * e["full_exact"], 1) for e in hist if "full_exact" in e],
            "loss": [round(e["loss"], 4) for e in hist],
        }
        jpg(os.path.join(d, "viz", "pattern_evolution.png"), os.path.join(OUT, "img", "train", key, "evolution.jpg"),
            width=1600)
        print("exported training", key)
    json.dump(training, open(os.path.join(OUT, "data", "training.json"), "w"))
    jpg("results/board_eval_iso400/eval_exp2_iso400_avg2_best_errors.png", os.path.join(OUT, "img", "board_learned.jpg"))
    jpg("results/board_eval_iso400/eval_baseline_random_K4_p3_errors.png", os.path.join(OUT, "img", "board_random.jpg"))
    jpg("results/exp3_objects/train_scene_white.png", os.path.join(OUT, "img", "exp3_scene.jpg"))


if __name__ == "__main__":
    main()
