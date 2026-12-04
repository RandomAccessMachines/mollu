# B336 independent review · Calibrated classifier scores

Reviewed freezes `6eb35c3` and `73ce4bc` and result `f0cf7bc`. The independent replay checks the original Optdigits ZIP hash and each B046 split digest. It keeps the 3,058 fit rows separate from the 765 every-fifth validation rows and all 1,797 held rows. The checker reconstructs the original integer hidden and score computation, fits each frozen ridge system by fraction-free elimination, and compares the quantized validation losses and selected held outcomes to the receipt. [Frozen scope](../batches/336-live-score-calibration-spec.md) · [Main receipt](../../benchmarks/batch-336-live-score-calibration.json) · [Independent checker](../../experiments/review_b336_calibration.py)

| Readout | Selected ridge | Held mean squared-error sum | Held top-1 |
| --- | ---: | ---: | ---: |
| Score only | 1/4 | 0.2623417664489153 | 1,612 / 1,797 |
| Score and squared margin | 4 | 0.2622347790766394 | 1,612 / 1,797 |

The exact relative reduction is `82536794993109732617/202386955908046154366976`, or about 0.04078%. This misses the frozen 1% gate. The uncalibrated classifier also gets 1,612 correct. Public composition into the second head reproduces every exact held numerator at denominators `2²⁴` and `2³⁶`. The score-only incumbent needs no margin or extra square. The joint CSE circuit needs one shared margin square and can fold the remaining taps into the same public contraction. This compares readout utility to its stronger tuned incumbent and keeps any encrypted performance question separate.

The independent training-center audit reproduces 17,952 centered wraps and 114 different-word residue repeats for score only, and 17,970 wraps and 107 repeats for the joint path at `T=147457`. In joint output zero, held rows 337 and 580 produce `3954033709` and `11236050197`. They differ by `49384·T`, so a change of public center cannot fix that collision. The separate square's prior decoder does not supply a decoder for the new ten-word output contract.

Archived prefix replays answer a separate question. Plainly projecting the BGV square from live Q1 to the score's Q0 changes all 4,096 field outputs in each of four encrypted draws. The transparent draw remains correct. Projecting the archived CI square from Q2 to Q1 changes all 8,192 signed coefficients in each of six encrypted or warmup draws. This coefficient comparison gives no CI slot-error estimate for a new circuit. Exact CI scale matching requires 182-bit and 126-bit integer factors. The independently recomputed retained-basis reply sizes of 9,492,512 B for BGV and 12,718,112 B for CI are degree-eight frame forecasts, with no realized new encryption, relinearization, or scale-alignment certificate. [Detailed results](../batches/336-live-score-calibration.md) · [B321 donor](../batches/321-bgv-native-sparse.md) · [B319 donor](../batches/319-ci-n8192-native.md)

The independent Python 3.12.12 replay passed on Darwin ARM64 under the local CPU allocator. Reproduce against the pinned local data archive with:

```sh
python3.12 -B -S -m experiments.review_b336_calibration .check/b040/optdigits.zip \
  --receipt benchmarks/batch-336-live-score-calibration.json
```
