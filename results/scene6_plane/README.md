# Scene 6: slanted plane (plain grey cardboard)

Plain mid-grey cardboard leaning from the shelf front back toward the board (relative depth 5 to 44 projector
columns from top to bottom). Plane pixels (29,518, magenta in plane_mask.png) are found automatically as in the
other scenes, but the board reference surface is fitted with the cardboard's columns left out, because the
cardboard reaches into the rows normally used for the fit:

    .venv/bin/python plane_scene.py results/scene6_plane --fit-rows 0.55 --exclude-cols 150,360 --min-blob 5000

Two measures (projector columns):
* **vs ground truth**: correspondence error against the 40-pattern phase-shifting reference.
* **flatness**: each method's own decoded columns, fitted with a plane (RANSAC, so gross errors do not pull the
  fit), and the scatter around that plane (plane_summary.md, plane_residuals.png). No ground truth is used.

| Method | Images | vs GT within 1 | vs GT gross (>10) | Within 1 col of its own plane | RMS around plane (inliers) |
|---|---|---|---|---|---|
| Ground truth (phase shifting) | 40 | - | - | 100.0% | 0.43 |
| Gray code 10 bit | 12 | 99.5% | 0.0% | 98.3% | 0.64 |
| Learned (exp2) | 4 | 95.8% | 4.1% | 95.6% | 0.53 |
| Learned (exp3, objects) | 4 | 94.5% | 5.3% | 94.4% | 0.53 |
| Learned (exp1) | 4 | 93.7% | 6.1% | 93.5% | 0.55 |
| Random | 4 | 74.8% | 24.2% | 74.7% | 0.54 |
| Gray code 7 bit | 9 | 40.4% | 0.0% | 40.1% | 2.39 |
| MPS period 32 | 4 | 31.5% | 66.4% | 27.1% | 1.16 |
| 4-step phase shift | 4 | 25.6% | 1.6% | 56.1% | 1.85 |
| MPS period 16 | 4 | 17.1% | 82.9% | 4.6% | 2.50 |
| Gray code 4 bit | 6 | 6.0% | 61.4% | (staircase, not meaningful) | |

Take-away: on a plain, evenly lit, medium-bright surface the 4 learned patterns put ~96% of pixels within one column,
close to 10-bit Gray code (12 images). Where they decode, their scatter around the plane (0.53 col) is about as
small as Gray code's (0.64). The gap to Gray code on the other scenes comes from dark or textured regions.
Board drift during capture: median 0.018 columns. Full-frame accuracy (incl. board): exp2 68.3% exact.
