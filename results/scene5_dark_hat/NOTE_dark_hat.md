# Dark hat: what the automatic object mask misses

The hat is almost black (white-image brightness 0.087 vs 0.58 on the board; white-minus-black contrast 0.072 vs 0.572).
The 40-pattern ground truth is valid on only 16.6% of the hat crown (box rows 270-360, cols 160-330), and those valid
pixels are scattered, so the morphological object mask drops them. The automatic "object" in object_mask.png /
depth_comparison.md is therefore only the front edge of the shelf, NOT the hat. Use the numbers below for the hat.

Correspondence error on the 2,540 hat pixels that have ground truth:

| Method | Images | Within 1 col | Gross (>10) |
|---|---|---|---|
| Gray code 10 bit | 12 | 93.0% | 2.0% |
| Learned (exp1) | 4 | 37.8% | 60.2% |
| Learned (exp3, objects) | 4 | 35.9% | 58.0% |
| Learned (exp2) | 4 | 34.9% | 63.3% |
| Gray code 7 bit | 9 | 26.7% | 1.7% |
| Random | 4 | 19.6% | 78.1% |
| MPS period 32 | 4 | 13.0% | 84.1% |
| MPS period 16 | 4 | 8.2% | 91.5% |
| 4-step phase shift | 4 | 6.7% | 57.5% |
| Gray code 4 bit | 6 | 4.8% | 72.4% |

Take-away: on a very dark object all 4-image codes drop to about half their accuracy on the mugs (learned ~36% vs ~70%),
though learned patterns still beat random by ~16 points. Binary Gray code, which only needs to decide bright vs dark,
is barely affected. (These are the pixels where ground truth worked at all, so they are the brighter parts of the hat;
on the rest nothing, including the reference, can measure depth.)
