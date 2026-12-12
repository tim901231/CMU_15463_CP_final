# Auto-Tuning Structured Light with Optical SGD

CMU 15-463/663/862 Computational Photography, final project (Chung-Ting Tsai).

**Website with interactive results (training, comparisons, 3D viewer):
https://tim901231.github.io/CMU_15463_CP_final/**  ·  Report: [`report/paper/report.pdf`](report/paper/report.pdf)
·  Slides: [`report/slides/osgd_talk.pptx`](report/slides/osgd_talk.pptx)

A from-scratch implementation of Chen, Mirdehghan, Fidler & Kutulakos, *Auto-Tuning Structured Light
by Optical Stochastic Gradient Descent* (CVPR 2020), for a consumer projector + Nikon D3500 (live view
over USB) on macOS. It also runs on a simulated projector-camera pair, so you can test
without hardware. No code from the paper's authors was used.

## Results in short

Four learned patterns, 960 projector columns, ZNCC decoder. % of object pixels within one projector column of a
40-pattern phase-shifting ground truth, on scenes never used for training:

| Method | Images | Cap | Mugs | Figures | Dark hat | Plane |
|---|---|---|---|---|---|---|
| **Learned (exp2)** | 4 | **48.6** | **68.4** | **52.6** | 34.9 | **95.8** |
| Random patterns | 4 | 46.8 | 51.7 | 37.4 | 19.6 | 74.8 |
| Micro phase shifting (period 32) | 4 | 38.8 | 25.8 | 33.7 | 13.0 | 31.5 |
| 4-step phase shifting | 4 | 5.3 | 3.2 | 6.2 | 6.7 | 25.6 |
| Gray code, 10 bit | 12 | 78.3 | 88.9 | 89.2 | 93.0 | 99.5 |

* Training on the real system: 14% → 65% exact correspondence in about 40 iterations (4 minutes).
* Learned patterns are the best of all 4-image codes on every scene; 10-bit Gray code (12 images) is still better.
* Weak points: very dark surfaces, and changing the optics after training (projector defocus: 96% → 50%).

Details per experiment and scene: [`results/README.md`](results/README.md) and the README in each `results/` folder.

## What is in this repository

* `osgd/`, `*.py`: the implementation (table below) and the analysis scripts
  (`capture_scene.py`, `analyze_scene.py`, `depth_scene.py`, `compare_depth.py`, `plane_scene.py`,
  `make_3d_view.py`, `make_video.py`, `web_export.py`).
* `results/`: learned patterns and decoders (`patterns_best.npy`, `decoder_best.pt`), training logs and videos,
  per-scene figures, 3D videos and numbers. The raw per-pixel decode maps (`eval_*_maps.npz`, ~180 MB) and the
  per-frame training images are not included because of their size.
* `docs/`: the project website (GitHub Pages). `web_export.py` regenerates its data from the raw maps.
* `report/`: report (LaTeX + PDF) and slides.
* `calibration_prints/`: the printed random texture used as the training board.

| file | what it does | paper |
|---|---|---|
| `osgd/system.py` | projector window, DSLR (gphoto2) / webcam capture, simulator | Fig. 5 |
| `osgd/groundtruth.py` | multi-period phase shifting → accurate pixel-to-column map `g` | Sec. 4.1 |
| `osgd/jacobian.py` | optical image Jacobian: project `c` and `c + h·a`, take differences | Sec. 3, Eq. 9 |
| `osgd/decoder.py` | ZNCCp / ZNCC-NNp decoder, learned response `g()`, softmax loss | Eqs. 12–16 |
| `train.py` | the optical SGD loop | Fig. 3 (right) |
| `evaluate.py` | test patterns (yours or baselines) on a scene | |
| `check_setup.py` | finds the projector screen, latency, crop, pattern resolution → `setup.json` | |

Python environment: `.venv` (`pip install -r requirements.txt`; gphoto2 also needs
`brew install libgphoto2`).

## How to run

## 1. Simulation (no hardware)

```bash
.venv/bin/python train.py --sim --out runs/sim_k4_eps0
.venv/bin/python evaluate.py --sim --run runs/sim_k4_eps0 --sim-seed 7
.venv/bin/python evaluate.py --sim --baseline random --p 3 --sim-seed 7
```

Results on an unseen simulated board (K = 4, N = 320 columns):

| patterns / decoder | exact column | within 1 | MAE (cols) |
|---|---|---|---|
| sinusoids (4-step phase shift), ZNCC | 17.1% | 50.9% | 1.62 |
| band-limited random, ZNCC3 | 58.7% | 66.9% | 27.3 |
| **optical SGD, 0-tolerance penalty** | **86.8%** | **96.7%** | 3.04 |
| optical SGD, L1 penalty | 68.3% | 94.0% | **0.81** |
| optical SGD without Jacobian term (ablation) | 30.6% | 55.4% | 34.8 |

As in the paper, the penalty you pick changes what the patterns optimize for. Removing
the optically measured Jacobian loses most of the gain.

## 2. Real hardware

**Rig**
- Displays: set the projector to *Extended display* (System Settings → Displays).
- Camera: on the D3500 body, select **M mode**, Auto-ISO off, a fixed white balance, and
  **manual focus** (focus on the board). Use a low ISO (100–800) with a longer shutter;
  ISO 12800 is far too noisy. Leave the room dark.
- Scene: a flat **training board with a random texture**, such as a printed random grey
  pattern. It should fill most of the projection, and it must not move during training.
- Keep the projector and camera fixed. A tripod is essential.

**Steps**
```bash
# 1. calibrate the rig (aim/focus/exposure preview, latency, crop) -> setup.json
.venv/bin/python check_setup.py --gt-test

# 2. auto-tune 4 patterns for the 0-tolerance penalty (~1 hour)
.venv/bin/python train.py --setup setup.json --K 4 --penalty eps --eps 0 --out runs/real_k4_eps0

# 3. put a new object in front of the system and evaluate
.venv/bin/python evaluate.py --setup setup.json --run runs/real_k4_eps0
.venv/bin/python evaluate.py --setup setup.json --baseline sin --K 4
```
Press Ctrl-C at any time: the run is saved. Add `--resume` to continue it.

**Things to check if it doesn't learn**
- `check_setup.py --gt-test` repeatability should be well below 0.5 columns. If it isn't,
  set `"n_avg": 2` in `setup.json` or lower the ISO.
- macOS's `ptpcamerad` grabs the camera. The code kills it before connecting. Close Photos
  and Image Capture.
- Captures look smeared or mixed between patterns: increase `"settle"` in `setup.json`.
- Each capture takes about settle + 0.05 s. About 7000 captures (1000 iterations) is
  roughly an hour.

## Options worth knowing
`--K` number of shots · `--p 1|3|5` decoder neighbourhood · `--nn` ZNCC-NN decoder ·
`--penalty eps|l1|l2|l1trunc` (+ `--eps`) · `--lr` · `--h` Jacobian step · `--jac-avg`
frames per Jacobian capture (raise it if the camera is noisy) · `--no-shift`,
`--no-jacobian` ablations.

## Differences from the paper
- The camera is a DSLR's 640×424 live-view stream, so pattern columns are coarser than
  projector pixels (`col_scale`, chosen so that about one camera pixel = one column).
- Ground truth uses multi-period phase shifting (8 shifts × ~5 periods) instead of their
  160 phase-shift + 30 optimized patterns cross-check.
- Each Jacobian is re-measured together with each new random circular shift (every 15
  iterations), because the projector's non-linearity makes the Jacobian depend on the
  pattern value at each column.
