# Unseen scene 1: a cap in front of the training board

Captured 2026-12-12, right after exp2, same rig (ISO 400, 1/30 s, f/5.3, 960 columns).
A baseball cap on a small shelf in front of the board, about 7.6% of the frame. Patterns were **not**
re-trained for this scene. Test images: 1 frame per pattern. Ground truth: phase shifting, 2 frames averaged.

## How the cap is separated from the board
`analyze_scene.py` fits a smooth surface (cubic in x, y) to the ground truth on the rows above the cap
(the board is flat) and extends it downward. Pixels more than 4 columns off that surface are "object"
(magenta in `object_mask.png`): the cap plus the front edge of the shelf. "Board" excludes a margin
around the object. Pixels in the cap's shadow have no ground truth and are left out of every number.

## Results (`scene_summary.json`, figure `scene_errors.png`)

| Patterns (K = 4, ZNCC3) | Cap: exact | Cap: ≤1 col | Cap: MAE | Board: exact | Board: ≤1 | Whole frame: exact |
|---|---|---|---|---|---|---|
| **exp2 best** | **40.7%** | **49.2%** | 108.0 | **66.9%** | 76.7% | **63.7%** |
| exp1 best | 37.5% | 46.0% | 116.7 | 66.7% | **76.9%** | 63.3% |
| Random band-limited | 36.2% | 45.1% | 128.3 | 49.1% | 56.1% | 47.5% |
| MPS, period 32 | 27.9% | 37.4% | 48.9 | 11.4% | 23.2% | 12.7% |
| MPS, period 16 | 14.9% | 16.6% | **43.4** | 11.3% | 13.6% | 11.6% |
| 4-step sinusoid | 1.9% | 5.3% | 16.0 | 2.5% | 7.3% | 2.4% |

Repeatability: `repeat_run1/` is an earlier full pass on the same scene (no per-pixel maps saved). Whole-frame
exact: exp2 best 63.7% / 63.7%, exp1 best 63.2% / 63.3%, random 46.5% / 47.5%, so runs agree within ~1 point.

## Observations
- **The learned patterns still rank first on unseen geometry**, but by a much smaller margin: +4.5 points over
  random on the cap, against +18 points on the board. They were tuned on a flat, evenly lit, textured board, and
  the cap is curved, more strongly foreshortened, partly dim near its edges, and has a different (smooth,
  printed) surface. The paper also reports its biggest gains on scenes similar to the training one.
- exp2 does a bit better than exp1 on the cap (40.7% vs 37.5%), although the two are tied on the board.
- The MPS patterns do relatively *better* on the cap than on the board (28% vs 11% for period 32). The cap's
  smooth, bright surface suits phase-based codes, while the dark texture cells on the board do not. Their mistakes
  are also small (MAE ~45 columns, lower than the learned patterns' 108). With ZNCC decoding at 960 columns they
  remain far below the learned patterns in exact matches.
- On the board itself, exp2 reaches 66.9% exact here vs 65.2% in the board-only test: no loss from the scene change.

## Reproduce
```bash
.venv/bin/python evaluate.py --setup setup.json --run results/exp2_iso400_avg2 --best --save-maps --out <folder>
.venv/bin/python evaluate.py --setup setup.json --baseline random --K 4 --p 3 --save-maps --out <folder>
.venv/bin/python analyze_scene.py <folder>
```

## Relative depth (no calibration): `depth_scene.py`
The board's own correspondence surface is subtracted from each correspondence map. What remains is a
disparity relative to the board plane: 0 on the board, larger the further a point sticks out towards
the camera. Units are projector columns, not millimetres (that would need camera + projector calibration).
The cap's front sits ~100 columns in front of the board (board residual: 0.23 columns median).

- `depth_relative.png`: overview. Scene, ground-truth depth, and the depth from 4 images with the learned
  patterns (raw and 5×5 median-filtered), random patterns, and MPS period 32.
- `depth_closeup.png`: the cap with the colour range stretched to the cap, so its curvature is visible
  (ground truth vs learned patterns + median filter).
- `depth_3d.png`, `depth_3d_side.png`: 3D surface of the ground-truth depth.
- `depth_gt.png`, `depth_<method>.png`: the individual colour maps.

```bash
.venv/bin/python depth_scene.py results/scene1_hat
```

## Depth comparison with fixed-code structured light: `compare_depth.py`
Added after the first analysis: **Gray code** with 4, 7 and 10 bits, decoded the classic way (threshold
each image at the mean of an all-white and an all-black capture, so K + 2 images). Same scene, same rig,
each with its own fresh ground truth. Since relative depth = correspondence − board surface, the depth
error equals the correspondence error (projector columns). The object mask here is the cap only (largest
blob, 15.5k px; the shelf edge is excluded: `compare_depth.py results/scene1_hat --min-blob 6000`), so the numbers differ slightly from the table above.

| Method | Images | Cap: ≤1 col | ≤2 | ≤5 | >10 (gross) | Cap: median error | Board: ≤1 |
|---|---|---|---|---|---|---|---|
| Gray code 10 bit | 12 | **78.3%** | **93.1%** | 97.2% | 2.6% | **0.8** | **95.4%** |
| Gray code 7 bit | 9 | 39.7% | 64.9% | **97.5%** | **2.3%** | 1.9 | 39.8% |
| **Learned (exp2), ZNCC3** | **4** | 48.6% | 48.7% | 48.8% | 50.7% | 21.7 | 75.4% |
| Learned (exp1), ZNCC3 | 4 | 47.4% | 47.5% | 47.9% | 51.5% | 31.8 | 75.5% |
| Random, ZNCC3 | 4 | 46.8% | 47.0% | 47.4% | 51.6% | 21.2 | 56.0% |
| MPS period 32, ZNCC3 | 4 | 38.8% | 39.3% | 39.4% | 60.6% | 32.0 | 23.5% |
| MPS period 16, ZNCC3 | 4 | 15.9% | 16.0% | 16.0% | 84.0% | 32.0 | 13.8% |
| 4-step phase shift, ZNCC3 | 4 | 5.3% | 8.7% | 19.9% | 63.1% | 13.6 | 7.3% |
| Gray code 4 bit | 6 | 4.5% | 7.5% | 16.3% | 71.0% | 16.2 | 4.7% |

Ground truth: multi-frequency phase shifting, 40 patterns (2 frames each).
Figure: `depth_comparison.png` (cap close-ups on one colour scale; white = depth beyond the cap's range,
i.e. a gross decoding error). Whole-frame exact / ≤1: Gray 4 bit 1.6% / 4.7%, 7 bit 13.2% / 39.7%,
10 bit 47.5% / 93.8%.

### What it shows
- **With enough images, the fixed code wins.** 10-bit Gray code (12 images) gets 93% of the cap within
  2 columns, with almost no gross errors. 4-image ZNCC codes get about half the cap right and the other half
  badly wrong (errors are all-or-nothing: ≤1 and ≤5 are nearly the same).
- **At the same small budget, the learned patterns are the best tested.** With 4 projected images:
  learned 48.6% within 1 column on the cap and 75.4% on the board, against random 46.8% / 56.0%, MPS ≤39% /
  24%, single-frequency phase shift 5% / 7%. 4-bit Gray code (6 images incl. references) is 4.5%: it only has
  16 stripes, so it can never resolve 960 columns.
- Gray-code errors are graceful (stair-steps, at most half a stripe off); ZNCC errors are not (a wrong match
  can be anywhere). That is why Gray 7 bit has lower ≤1 than the learned patterns but almost no gross errors.
- On the unseen cap the learned patterns are only ~2 points better than random; on the board (the scene they
  were trained on) they are ~19 points better. This is the main limitation of this reproduction: the patterns
  were tuned on one flat board and their advantage does not fully transfer to curved, differently-textured
  objects. Training on more varied scenes would be the next step.
- This matches the paper's framing: optical auto-tuning is about getting the most out of a **very small number
  of patterns** (e.g. for speed); it does not claim to beat long fixed codes that use many more images.
