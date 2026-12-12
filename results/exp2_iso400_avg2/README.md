# Experiment 2: more light, 2-frame averaging, constant learning rate

Run date: 2026-12-12. Raw run (all 41 snapshots): `runs/exp2_iso400_avg2/`.

## What changed from exp1
- Camera **ISO 400** (was 200): dark texture cells go from ~32/255 to ~64/255; 0.2% of pixels clip.
- **2 frames averaged** per capture (`setup.json` `n_avg` 2) and for every Jacobian measurement (`--jac-avg 2`).
- Learning rate 0.02 held **constant** (`--lr-decay-every 100000`), 400 iterations instead of 1000.
- The best snapshot (by full-frame accuracy) is now saved with **its own decoder** (`decoder_best.pt`).
- Camera code now reconnects when live view drops out. That happened 31 times in this run (the D3500 live
  view stops periodically), and every time it recovered without affecting the run.

Otherwise the setup is the same as exp1: same board, same camera position (re-focused after a battery swap;
sharpness checked against exp1 with `focus_check.py`), 1/30 s, f/5.3, 960 columns, K = 4, ZNCC3 (p = 3),
0-tolerance penalty. Ground truth was 96.9% valid at every re-measurement (94.5% in exp1).
About 36 minutes and 2800 captures. Full arguments: `args.json`.

## Results on the training board (all re-measured at ISO 400; test images 1 frame per pattern, fresh ground truth with 2-frame averaging)

| Patterns | Exact | Within 1 column | Mean error (columns) |
|---|---|---|---|
| **exp2 best (iteration 340)** → `patterns_best.npy` | **65.2%** | **75.1%** | 52.4 |
| exp1 best (iteration 160), re-evaluated at ISO 400 | 65.0% | 75.2% | 52.4 |
| exp2 final (iteration 399) → `patterns.npy` | 59.2% | 67.7% | 85.1 |
| Random band-limited + ZNCC3 | 47.3% | 54.7% | 111.9 |
| MPS (micro phase shifting), period 32, ZNCC3 | 12.4% | 23.7% | 65.8 |
| MPS, period 16, ZNCC3 | 11.8% | 14.1% | 50.5 |
| 4-step sinusoid + ZNCC3 | 2.2% | 6.9% | **12.8** |

JSON, error maps and correspondence maps: `../board_eval_iso400/`.
During training the best full-frame snapshot reached 68.8% exact (iteration 340). The 65.2% above is a separate
capture with a fresh ground truth and zero pattern shift.

## Observations
- **Most of the gain over exp1 comes from the extra light, not from better training.** exp1's patterns score
  65.0% at ISO 400, the same as exp2's. Training at the higher signal level converged faster (60% at iteration 5,
  vs ~28% in exp1) and then held a steady plateau (65–69%) instead of declining. So the constant learning rate
  plus averaged Jacobians fixed the instability, but the pattern quality ceiling is about the same.
- Auto-tuned patterns beat random patterns with the same decoder by ~18 points (65.2% vs 47.3%), and the
  per-pixel phase-shift style codes (sinusoid, MPS) by far more. That matches the paper's ranking.
- The snapshot accuracy dips every ~30 iterations (see `viz/curves.png`), at the pattern-shift re-draws. Certain
  circular shifts of the pattern decode worse on this board. The final patterns (59.2%) caught one of those dips;
  use `patterns_best.npy`.
- **MPS is much weaker here than in the paper (52% for MPS16).** With only K = 4 images, MPS has one 3-shift
  frequency plus a single unshifted second frequency, so each column's code has a near-mirror twin. Decoded with
  ZNCC (not MPS's own decoder), this gets worse as the number of columns grows. In simulation it reaches 49% at
  N = 320 but only 22–29% at N = 960; real-world blur and noise bring it down to ~12%. Treat it as
  "MPS-style patterns + ZNCC decoder", not a faithful reproduction of MPS.
- The sinusoid has the lowest mean error because its mistakes are local (it is periodic, so it is almost never
  far off) but it is rarely exactly right.
- Caveats: still the training board, no unseen scene yet. One run, no repeats.

## Presentation visuals (`viz/`)
`optimization.mp4`, `snapshots.png`, `curves.png`, `pattern_evolution.png`, `frames/`. Also `patterns.png`
and `evolution_c1.png`.

## Re-evaluate on another scene
```bash
.venv/bin/python evaluate.py --setup setup.json --run results/exp2_iso400_avg2 --best
```
