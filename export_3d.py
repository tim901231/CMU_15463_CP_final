"""Export the 3D results of every test scene as coloured point clouds (.ply) in one zip, for submission.

    .venv/bin/python export_3d.py            # writes deliverables/optical_sgd_3d_results.zip

For each scene: ground truth (40 phase-shifting patterns), the learned patterns (4 images; exp3 too where it
was tested) and two fixed codes for comparison (random patterns, 4 images; 10-bit Gray code, 12 images).
Depth is relative depth (decoded projector column minus the fitted board surface, no calibration), as in the
report. Decoded maps get the same 5x5 median filter and outlier removal as the report's Fig. 7.
The zip also holds the rotating 3D videos, the 3D stills and a README.
"""
import glob
import os
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analyze_scene import board_surface
from depth_scene import clean, wrap

OUT = "deliverables"
ZIP = os.path.join(OUT, "optical_sgd_3d_results.zip")
SCENES = [  # folder, short name, board-fit options (same as the report and website)
    ("scene1_hat", "1_cap", {}),
    ("scene2_cups", "2_mugs", {}),
    ("scene3_figures", "3_figures", {}),
    ("scene4_cups_again", "4_mugs_again", {}),
    ("scene5_dark_hat", "5_dark_hat", {}),
    ("scene6_plane", "6_slanted_plane", {"exclude": (150, 360)}),
    ("scene7_plane_defocus", "7_plane_defocused", {"exclude": (150, 360)}),
]
METHODS = [  # file stem, output name
    ("exp2_iso400_avg2_best", "learned_exp2_4images"),
    ("exp3_objects_best", "learned_exp3_4images"),
    ("baseline_random_K4_p3", "random_4images"),
    ("baseline_gray_K10", "graycode10bit_12images"),
]


def write_ply(path, X, Y, Z, rgb):
    n = len(X)
    header = ("ply\nformat binary_little_endian 1.0\n"
              "comment Optical SGD structured light, relative depth (no calibration)\n"
              "comment x, y: camera pixel (640x424 live view, y up); z: relative depth in projector columns\n"
              f"element vertex {n}\nproperty float x\nproperty float y\nproperty float z\n"
              "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n").encode()
    v = np.zeros(n, dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("r", "u1"), ("g", "u1"), ("b", "u1")])
    v["x"], v["y"], v["z"] = X, Y, Z
    v["r"], v["g"], v["b"] = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    with open(path, "wb") as f:
        f.write(header)
        f.write(v.tobytes())
    return n


def colours(D, white, vmax):
    """Turbo colour by depth (blue: board, red: closest), shaded by the scene's brightness under white light."""
    c = plt.get_cmap("turbo")(np.clip(D / vmax, 0, 1))[:, :3]
    c *= (0.35 + 0.65 * np.clip(white, 0, 1))[:, None]
    return (c * 255).round().astype(np.uint8)


def export_scene(folder, name, opts, tmp):
    d = os.path.join("results", folder)
    ref = np.load(os.path.join(d, "eval_exp2_iso400_avg2_best_maps.npz"))
    gt, valid, white = ref["gt"], ref["valid"].astype(bool), ref["white"]
    N = ref["patterns"].shape[1]
    fit_valid = valid.copy()
    if "exclude" in opts:
        x0, x1 = opts["exclude"]
        fit_valid[:, x0:x1] = False
    fit = board_surface(gt, fit_valid, fit_rows=0.55)
    d_gt = wrap(gt - fit, N)
    s = np.sign(np.median(d_gt[valid & (np.abs(d_gt) > 4)]))
    d_gt *= s
    vmax = float(np.percentile(d_gt[valid & (d_gt > 4)], 99))
    H, W = gt.shape
    Yp, Xp = np.mgrid[0:H, 0:W]

    files = []
    clouds = [("ground_truth_40patterns", d_gt, valid & (d_gt > -0.15 * vmax) & (d_gt < 1.3 * vmax))]
    for stem, out in METHODS:
        f = os.path.join(d, f"eval_{stem}_maps.npz")
        if os.path.exists(f):
            dm, ok = clean(s * wrap(np.load(f)["decoded"] - fit, N), valid, 5, vmax)
            clouds.append((out, dm, ok))
    for out, D, ok in clouds:
        path = os.path.join(tmp, f"{name}_{out}.ply")
        n = write_ply(path, Xp[ok], -Yp[ok], D[ok], colours(D[ok], white[ok], vmax))
        files.append((path, f"point_clouds/{name}/{name}_{out}.ply"))
        print(f"  {name}_{out}.ply  {n} points")
    for p in sorted(glob.glob(os.path.join(d, "3d_*.mp4")) + glob.glob(os.path.join(d, "3d_*_still.png"))):
        ext = "mp4" if p.endswith(".mp4") else "png"
        files.append((p, f"3d_views/{name}_3d_rotating.{ext}" if ext == "mp4" else f"3d_views/{name}_3d_still.png"))
    return files


README = """Optical SGD for structured light: 3D results
Chung-Ting Tsai, CMU 15-463/663/862 Computational Photography, final project

Interactive version (rotate the point clouds in the browser):
  https://tim901231.github.io/CMU_15463_CP_final/
Code: https://github.com/tim901231/CMU_15463_CP_final

point_clouds/<scene>/  coloured point clouds (.ply), one per method:
  ground_truth_40patterns   phase shifting with 40 patterns (reference)
  learned_exp2_4images      patterns learned with optical SGD, 4 images (main result)
  learned_exp3_4images      learned with objects in the training scene (scenes 3-7 only)
  random_4images            random patterns, 4 images (same decoder, not optimized)
  graycode10bit_12images    10-bit Gray code, 12 images (conventional code)
  Open with MeshLab or CloudCompare (free), or Blender (File > Import > Stanford PLY).

3d_views/  rotating 3D videos and stills of scenes 1-5 (ground truth left, learned patterns right).

Units: there is no camera-projector calibration, so depth is RELATIVE depth: the decoded projector
column minus the fitted board surface. x, y are camera pixels (640x424 live view, y up) and z is in
projector columns (larger = closer to the camera; the board is at z = 0). Colour = depth (blue: board,
red: closest), shaded by the scene's brightness. Decoded maps use a 5x5 median filter and drop
impossible depths, as in the report's Fig. 7. Accuracy numbers are in the report (Tables 3 and 4).

Scenes: 1 cap, 2 three mugs, 3 four figures, 4 the mugs re-placed, 5 a dark hat, 6 a slanted plane,
7 the same plane with the projector defocused.
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, "_ply")
    os.makedirs(tmp, exist_ok=True)
    files = []
    for folder, name, opts in SCENES:
        print(folder)
        files += export_scene(folder, name, opts, tmp)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("optical_sgd_3d_results/README.txt", README)
        for src, arc in files:
            z.write(src, "optical_sgd_3d_results/" + arc)
    for f in glob.glob(os.path.join(tmp, "*.ply")):
        os.remove(f)
    os.rmdir(tmp)
    print("wrote", ZIP, f"{os.path.getsize(ZIP) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
