# B317 · Nearest-divisor CI misses one fixed public headroom guard

The N8192 CI row preserves the downstream scales near `2^50`, `2^56` and `2^112` with exact `Q < 2^214`. It is rejected by its frozen public headroom guard. On the second calibration panel, the directed *upper bound* on the centered-square coefficient peak divided by its active modulus is in `[0.375048196229432, 0.375048196229433]`, above `3/8`. The variance-based envelope causes this miss. It gives neither a coefficient witness nor an encrypted failure, and the computed envelope remains inside the centered half interval. [Freeze](317-ci-preserved-scales-spec.md) · [Exact receipt](../../benchmarks/batch-317-ci-preserved-scales-scout.json)

The ordered Q is `[288230376150630401, 557057, 709314416096772097, 17592186175489, 12230197249]`. The first physical divisor `12230197249` is `393215` below the exact target `12230590464`. The second physical divisor `17592186175489` is nearest the original second-layer divisor under the native order-32768 rule. The exact largest exposure is `24503687481159841177076144107014520160377824720657472623834759169`, with descriptive `log₂ Q ≈ 213.896396945`. The two stage scales are slightly above their original targets, and the square-scale-to-retained-modulus ratio is roughly `1.000128523` times B312. The other public panel and both clear qualification cohorts retain the 3/8 envelope. The projected original scores are within the same guard at Q1 on all four panels. [B312 capacities and physical tags](312-ci-precision-headroom-scout.md) · [B314 ordinary-table scope](314-security-fairness-scout.md)

The workload keeps 4,096 independent queries in an N8192 ring with `LogDimensions.Cols=12`. In the ideal chart, `Y=X²` embeds each small-ring coefficient at an even index without multiplying it. Each Lattigo Galois-order root restricts to the old one modulo 16384 and the logical ordering repeats twice. The clear coefficient envelope thus keeps the same moments while the coefficient arrays retain full physical width. This argument concerns the clear subring image. Actual encrypted phase, division and decode still need testing at this layout. [Pinned CI encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/encoder.go#L219-L331) · [Pinned sparse transform](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/utils.go#L187-L231)

| Complete tight frame geometry | B312 native N4096 | B317 projected N8192 |
| --- | ---: | ---: |
| 64-column request | 14,811,168 B | 28,442,656 B |
| Ten degree-four original scores | 1,996,832 B | 3,993,632 B |
| Degree-eight square | 635,936 B | 1,271,840 B |
| Total | 17,443,936 B | 33,708,128 B |
| Evaluation-key payload | 0 B | 0 B |

At the smaller input scale, the same absolute input perturbation would be `1024/27` times as large in decoded units. This sensitivity does not model stage error, fresh masks or nearest-division residuals. No native experiment, estimator or timing ran. The exact replay regenerates four cohorts from their pinned public data and checks all archived B312 stage bounds before evaluating the frozen candidate. [Replay](../../experiments/stories_b317_ci_preserved_scales.py)

```sh
python3.12 -B -S -m experiments.stories_b317_ci_preserved_scales --verify
```

Keep this row closed. A separately frozen one-prime sizing test can ask whether the third retained limb alone buys the missing square headroom while leaving the input, score prefix, both divisors and stage scales fixed.
