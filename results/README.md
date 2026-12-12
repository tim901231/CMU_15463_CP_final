# Results index

One folder per experiment. Each has a `README.md` (settings, results table, observations),
the patterns and decoder (usable with `evaluate.py --run <folder> [--best]`), logs, evaluations
and presentation visuals.

| Experiment | What changed | Best exact (training board) | Folder |
|---|---|---|---|
| exp1 | first real run: ISO 200, 1 frame/capture, lr 0.02 with decay, 1000 iterations | 62.1% at ISO 200 (iteration 160); 65.0% re-evaluated at ISO 400 | [exp1_iso200_lr0.02](exp1_iso200_lr0.02/README.md) |
| exp2 | ISO 400, 2-frame averaging (captures and Jacobians), constant lr, 400 iterations | **65.2%** (iteration 340) | [exp2_iso400_avg2](exp2_iso400_avg2/README.md) |

## Comparison on the training board (ISO 400, test images 1 frame per pattern, fresh ground truth): [board_eval_iso400/](board_eval_iso400)

| Patterns (K = 4, ZNCC3 decoder) | Exact | Within 1 column | Mean error (columns) |
|---|---|---|---|
| exp2 best | **65.2%** | 75.1% | 52.4 |
| exp1 best | 65.0% | **75.2%** | 52.4 |
| Random band-limited | 47.3% | 54.7% | 111.9 |
| MPS, period 32 | 12.4% | 23.7% | 65.8 |
| MPS, period 16 | 11.8% | 14.1% | 50.5 |
| 4-step sinusoid | 2.2% | 6.9% | **12.8** |

Older exp1-session baselines (ISO 200, 1 frame): random + ZNCC3 42.2%, sinusoid + ZNCC3 3.2%.

## Unseen scene 1: a cap in front of the board: [scene1_hat/](scene1_hat/README.md)

| Patterns (K = 4, ZNCC3) | Cap: exact | Cap: ≤1 col | Board: exact | Whole frame: exact |
|---|---|---|---|---|
| exp2 best | **40.7%** | **49.2%** | **66.9%** | **63.7%** |
| exp1 best | 37.5% | 46.0% | 66.7% | 63.3% |
| Random band-limited | 36.2% | 45.1% | 49.1% | 47.5% |
| MPS, period 32 | 27.9% | 37.4% | 11.4% | 12.7% |
| MPS, period 16 | 14.9% | 16.6% | 11.3% | 11.6% |
| 4-step sinusoid | 1.9% | 5.3% | 2.5% | 2.4% |

Figure for slides: `scene1_hat/scene_errors.png`.

## Depth vs fixed-code structured light (cap scene): [scene1_hat/depth_comparison.md](scene1_hat/depth_comparison.md)

| Method | Images | Cap: ≤1 col | Cap: ≤2 | Cap: gross (>10) | Board: ≤1 |
|---|---|---|---|---|---|
| Gray code 10 bit | 12 | **78.3%** | **93.1%** | 2.6% | **95.4%** |
| Gray code 7 bit | 9 | 39.7% | 64.9% | **2.3%** | 39.8% |
| Learned (exp2) | 4 | 48.6% | 48.7% | 50.7% | 75.4% |
| Random | 4 | 46.8% | 47.0% | 51.6% | 56.0% |
| MPS period 32 | 4 | 38.8% | 39.3% | 60.6% | 23.5% |
| 4-step phase shift | 4 | 5.3% | 8.7% | 63.1% | 7.3% |
| Gray code 4 bit | 6 | 4.5% | 7.5% | 71.0% | 4.7% |

Best of the 4-image methods; a 12-image Gray code is far better. Figures: `scene1_hat/depth_comparison.png`,
`scene1_hat/depth_relative.png`, `scene1_hat/depth_closeup.png`, `scene1_hat/depth_3d.png`.

## Unseen scene 2: three mugs: [scene2_cups/](scene2_cups/README.md)

| Method | Images | Mugs: exact | Mugs: ≤1 | Mugs: ≤2 (depth) | Mugs: gross (>10) | Board: ≤1 |
|---|---|---|---|---|---|---|
| Gray code 10 bit | 12 | 41.2% | **88.5%** | **97.7%** | **0.3%** | **95.2%** |
| **Learned (exp2)** | 4 | **60.8%** | 69.6% | 68.6% | 31.0% | 76.2% |
| Learned (exp1) | 4 | 49.1% | 58.2% | 57.5% | 41.9% | 77.7% |
| Random | 4 | 44.5% | 52.6% | 51.9% | 47.5% | 56.4% |
| MPS period 32 | 4 | 16.6% | 25.7% | 26.6% | 73.4% | 23.7% |
| Gray code 7 bit | 9 | 13.8% | 40.6% | 67.1% | 0.4% | 39.6% |
| 4-step phase shift | 4 | 1.0% | 3.3% | 5.9% | 74.3% | 7.3% |
| Gray code 4 bit | 6 | 1.5% | 4.3% | 7.0% | 70.7% | 4.7% |

On the mugs the learned patterns keep a +16-point lead over random (only +4 on the cap).
Figures: `scene2_cups/depth_comparison.png`, `scene2_cups/scene_errors.png`, `scene2_cups/depth_closeup.png`.
