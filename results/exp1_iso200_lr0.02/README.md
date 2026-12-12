# Experiment 1: first real-hardware optical SGD run

Run date: 2026-12-12. Raw run (all 101 snapshots): `runs/real_k4_eps0_lr0.02/`.

## Setup
- Projector: S2-TEK TV, 1920×1080, extended display. Camera: Nikon D3500 live view (640×424 JPEG).
- Camera: M mode, **ISO 200**, 1/30 s, f/5.3. Room dark.
- Scene: flat wall with the printed random-texture board (`calibration_prints/random_texture_*`).
- `setup.json` (copied here): 960 pattern columns (`col_scale` 2), settle 0.36 s, 1 frame per capture.
- Training: K = 4 patterns, 0-tolerance penalty, ZNCC3 decoder (p = 3) with learned response curve,
  lr 0.02 (halved every 350 iterations), 1000 iterations, Jacobian every 15 iterations (B = 7, h = 0.1, 1 frame).
  About 57 minutes and 6900 captures. Full arguments: `args.json`.

## Results (evaluated on the same training board, with freshly measured ground truth)

| Patterns | Exact | Within 1 column | Mean error (columns) |
|---|---|---|---|
| Auto-tuned, best snapshot (iteration 160) → `patterns_best.npy` | **62.1%** | **71.6%** | 59.4 |
| Auto-tuned, final (iteration 999) → `patterns.npy` | 53.6% | 62.8% | 92.4 |
| Auto-tuned at lr 0.001 (stopped at iteration ~470; `runs/real_k4_eps0_lr0.001`) | 46.5% | 54.1% | 109.5 |
| Random band-limited patterns + ZNCC3 | 42.2% | 48.8% | 126.8 |
| Random band-limited patterns + ZNCC (p = 1) | 2.3% | 3.5% | 232.5 |
| 4-step sinusoid + ZNCC3 | 3.2% | 9.7% | **9.8** |
| 4-step sinusoid + ZNCC (p = 1) | 2.5% | 7.4% | 12.7 |

Per-method JSON, error maps and correspondence maps: `eval/`.

## Observations
- Training reached ~62% exact within 40 iterations, peaked at 64% (full frame) around iterations 130–160,
  then slowly declined after the first learning-rate halving (iteration 350) as pattern contrast shrank
  (std 0.235 → 0.18). Simulation does not show this decline, which suggests noisy real Jacobians.
- With lr 0.001 the patterns stayed at low contrast (values 0.31–0.66) and plateaued near 46%.
- Errors concentrate on the **dark texture cells**. White gaps and the bright (glare) region are almost
  all correct, so the limit is camera signal in dark areas at ISO 200.
- Caveats: evaluated on the training board itself (no unseen scene yet). The baselines are simple
  (random, sinusoid) and weaker than the paper's (MPS, à la carte). Single run, no repeats.
- `decoder_best.pt` is the **final** decoder: decoder weights were not stored per iteration in this run.
  Its learned response curve changes slowly, so it is a close stand-in.

## Presentation visuals (`viz/`)
`optimization.mp4` (training animation), `snapshots.png` (iterations 0/330/670/999, cf. paper Fig. 6),
`curves.png`, `pattern_evolution.png`, `frames/` (every frame as PNG).

## Re-evaluate on another scene
```bash
.venv/bin/python evaluate.py --setup setup.json --run results/exp1_iso200_lr0.02 --best
```
