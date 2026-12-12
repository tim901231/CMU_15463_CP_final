# Unseen scene 2: three mugs in front of the training board

Captured 2026-12-12, same rig as exp2 and scene 1 (ISO 400, 1/30 s, f/5.3, 960 columns). Three glazed
mugs (one steel travel mug, two ceramic) with handles, on the shelf in front of the board, ~9.7% of the frame.
Patterns were **not** re-trained. Test images: 1 frame per pattern; ground truth: phase shifting with
40 patterns (2 frames each), re-measured for every method.

Note: the camera hung on USB after the first 5 methods and was power-cycled. The last 4 (MPS period 32,
Gray 4/7/10) were captured after the restart; the camera had shifted by under 1 pixel and nothing in the
scene had moved (checked with white-light images). Every method has its own ground truth, so this does not
affect the scores.

## Accuracy (`scene_summary.json`, figure `scene_errors.png`; object = mugs + handles + shelf edge, 26.3k px)

| Patterns | Images | Mugs: exact | Mugs: ≤1 col | Board: exact | Board: ≤1 | Whole frame: exact |
|---|---|---|---|---|---|---|
| **Learned (exp2), ZNCC3** | 4 | **60.8%** | 69.6% | 66.8% | 76.2% | **65.2%** |
| Learned (exp1), ZNCC3 | 4 | 49.1% | 58.2% | **68.1%** | 77.7% | 65.1% |
| Random, ZNCC3 | 4 | 44.5% | 52.6% | 49.3% | 56.4% | 48.0% |
| Gray code 10 bit | 12 | 41.2% | **88.5%** | 48.3% | **95.2%** | 47.4% |
| MPS period 32, ZNCC3 | 4 | 16.6% | 25.7% | 12.3% | 23.7% | 12.7% |
| MPS period 16, ZNCC3 | 4 | 15.6% | 17.0% | 11.5% | 13.9% | 11.8% |
| Gray code 7 bit | 9 | 13.8% | 40.6% | 13.2% | 39.6% | 13.2% |
| Gray code 4 bit | 6 | 1.5% | 4.3% | 1.6% | 4.7% | 1.6% |
| 4-step phase shift, ZNCC3 | 4 | 1.0% | 3.3% | 2.4% | 7.3% | 2.2% |

Gray-code "exact" is capped near 50% by design: 10-bit stripes are 0.94 columns wide, so the stripe centre is
often 0.5–1 column off. Compare it on "≤1".

## Depth (`depth_comparison.md`, figures `depth_comparison.png`, `depth_relative.png`, `depth_closeup.png`, `depth_3d*.png`)
Relative depth = correspondence − board surface (projector columns); depth error = correspondence error.

| Method | Images | Mugs: ≤1 | ≤2 | ≤5 | >10 (gross) | Mugs: median error |
|---|---|---|---|---|---|---|
| Gray code 10 bit | 12 | **88.9%** | **97.7%** | **99.5%** | **0.3%** | 0.6 |
| **Learned (exp2), ZNCC3** | **4** | 68.4% | 68.6% | 68.7% | 31.0% | **0.4** |
| Gray code 7 bit | 9 | 40.7% | 67.1% | 99.5% | 0.4% | 1.9 |
| Learned (exp1), ZNCC3 | 4 | 57.4% | 57.5% | 57.9% | 41.9% | 0.5 |
| Random, ZNCC3 | 4 | 51.7% | 51.9% | 52.2% | 47.5% | 0.8 |
| MPS period 32, ZNCC3 | 4 | 25.8% | 26.6% | 26.6% | 73.4% | 32.4 |
| MPS period 16, ZNCC3 | 4 | 16.8% | 16.8% | 16.9% | 83.1% | 31.9 |
| Gray code 4 bit | 6 | 4.3% | 7.0% | 15.7% | 70.7% | 16.7 |
| 4-step phase shift, ZNCC3 | 4 | 3.2% | 5.9% | 14.5% | 74.3% | 18.5 |

## Observations
- **Here the learned patterns transfer well.** On the mugs exp2 gets 60.8% exact, +16 points over random
  (44.5%), close to its lead on the board (+17.5). On the cap (scene 1) the lead was only ~4 points. The mugs are
  bright, fairly matte cylinders facing the camera, closer to the conditions the patterns were tuned on than the
  cap's dark, steep, logo-covered surface.
- **exp2 clearly beats exp1 on the mugs** (60.8% vs 49.1%) though they tie on the board. The patterns trained at
  higher signal (ISO 400, averaged Jacobians) generalise better.
- As in scene 1, a longer fixed code wins: 10-bit Gray code (12 images) puts 97.7% of mug pixels within 2 columns
  with almost no gross errors. Among methods with **4 images**, the learned patterns are best by a wide margin.
- ZNCC errors stay all-or-nothing (≤1 ≈ ≤5), while Gray-code errors are small stair-steps.
- Handles are thin and partly shadowed; most methods lose them, the 40-pattern ground truth and Gray 10-bit keep them.

## Reproduce
```bash
.venv/bin/python analyze_scene.py results/scene2_cups
.venv/bin/python depth_scene.py results/scene2_cups
.venv/bin/python compare_depth.py results/scene2_cups
```
