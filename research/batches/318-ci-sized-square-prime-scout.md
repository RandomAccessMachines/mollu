# B318 · One larger retained CI limb passes the public screen

Sizing only the third retained prime restores the frozen B317 guard on both public panels and both clear qualification fixtures. Use the single N8192 CI candidate `[288230376150630401, 557057, 709405579511070721, 17592186175489, 12230197249]`. The exact Q product remains below `2^214`, with descriptive `log₂ Q ≈ 213.896582353`. This selects a native correctness experiment. [Freeze](318-ci-sized-square-prime-spec.md) · [Exact receipt](../../benchmarks/batch-318-ci-sized-square-prime-scout.json)

With `S` the larger of the physical squared scale and its rounded tag, and `U²` the square of the centered ideal coefficient envelope, the guard is `(8SU/3)² ≤ Qactive²`. The larger of the two public requirements is `113902690940888595821481457709233151977583` for the active square modulus. Dividing upward by `Q0*Q1` requires the third prime to be at least `709405579511007064`. The first residue-class point `709405579511037953` is composite, and the next point is the selected prime. The verifier checks the two directed round-ups, the skipped grid point and exact splitting roots. The selected prime uses the same 60-bit word width. [Selection and replay](../../experiments/stories_b318_ci_sized_square_prime.py)

| Panel | Directed enclosure of the largest computed bound relative to its active Q |
| --- | --- |
| B310 public 0 | [0.369693139944659, 0.369693139944660] |
| B310 public 1 | [0.374999999999966, 0.374999999999967] |
| B301 mixed, clear replay | [0.293687959663117, 0.293687959663118] |
| B303 warmup, clear replay | [0.353077080689907, 0.353077080689908] |

The input tag `27*2^37`, both physical divisors, score prefix, and all intermediate tags stay fixed. The projected frames are `28,442,656 B`, `3,993,632 B`, and `1,271,840 B`, with **33,708,128 B** total and zero evaluation-key bytes. The changed limb is populated in the input and retained through the square. The ten original scores still return only Q0 and Q1. Public coefficient bounds and exact frame counts do not settle masked error, latency, residency or security. [B317 geometry and scale sensitivity](317-ci-preserved-scales-scout.md) · [B314 table scope](314-security-fairness-scout.md)

Run the unchanged contracted graph once with a transparent phase probe, then independently sampled client secrets and masks over the two existing cohorts. Check the 4,096 logical values in the repeated chart, the ten projected scores, the live contrast, the unrescaled square and the two physical drops. The B312 score and strict half-unit square gates remain in force. Diagnose a failure first at its input, first drop, score drop, or retained-square phase. Larger absolute decoded ingress error and changed rounding remain plausible because the input tag is 37.93 times smaller than B312's. No native code, timing or estimator was run in this scout. [B312 native endpoint](312-native-h47.md)

```sh
python3.12 -B -S -m experiments.stories_b318_ci_sized_square_prime --verify
```
