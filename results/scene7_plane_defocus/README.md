# Scene 7: slanted plane, projector defocused

Projector defocus on the slanted plane (29,518 px). Each capture scored against its own 40-pattern phase-shifting
ground truth (turning the focus ring also zoomed the image by a few columns, so the sharp reference cannot be reused).
Defocus level (defocus_level.json): stripe contrast left vs sharp = 4 px 0%, 8 px 14%, 16 px 64%, 32 px 91%.

| Method | Images | Sharp: within 1 col | Defocused: within 1 col | Change | Defocused gross (>10) |
|---|---|---|---|---|---|
| Gray code 10 bit | 12 | 99.5% | 89.3% | -10.3 | 0.0% |
| Learned (exp3, objects), ZNCC3 | 4 | 94.5% | 55.0% | -39.5 | 44.2% |
| Learned (exp2), ZNCC3 | 4 | 95.8% | 49.9% | -45.8 | 48.7% |
| Gray code 7 bit | 9 | 40.4% | 39.7% | -0.7 | 0.0% |
| Random, ZNCC3 | 4 | 74.8% | 38.3% | -36.6 | 59.4% |
| Learned (exp1), ZNCC3 | 4 | 93.7% | 36.2% | -57.5 | 63.3% |
| MPS period 32, ZNCC3 | 4 | 31.5% | 33.7% | +2.1 | 65.1% |
| 4-step phase shift, ZNCC3 | 4 | 25.6% | 28.4% | +2.8 | 0.9% |
| MPS period 16, ZNCC3 | 4 | 17.1% | 20.9% | +3.7 | 79.1% |
| Gray code 4 bit | 6 | 6.0% | 6.3% | +0.3 | 60.5% |
