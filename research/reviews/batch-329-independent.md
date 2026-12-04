# B329 independent review · Release anchoring and compact budget

Reviewed the F38 contract at `216b2ab` and exact replay `68392d8`. With R in F22 and V in F17, `R²−(R−32V)²` in F44 units equals `64V(R−16V)`. The candidate uses `V(R−16V)` directly in F38. The independent check rebuilds the archived fitted target, uses a 160-bit square-root enclosure and verifies the adverse positive inverse perturbation on row 16, tokens `[381,337]`, feature 35. The error lower bound for F4/F13 is `0.000506148764` against `0.0005`. F5/F12 retains the initial clean phase and fails both complete folds at both degrees in the independent coefficient CRT replay. [Frozen scope](../batches/329-release-anchor-spec.md) · [Main receipt](../../benchmarks/batch-329-release-anchor.json) · [Independent checker](../../experiments/review_b329_release_anchor.py)

For any admitted `Q0 > T`, the product `Q` is at least `(T+1)` times the smallest splitting prime, granting even reuse of that prime. The largest absolute centered wrap count decreases with the product. At the relaxed minimum, the count is at most 298,546,834,761 at N4096 and 185,492,935,329 at N8192, both below the respective plaintext primes. Since `Q` is invertible modulo `T` and plaintext batching is injective, any nonzero wrap then changes a lane. Exact high-tensor recovery at all lanes requires `Q ≥ 2‖tensor‖∞+1`. This scope assumes the fixed supplied phase and the stipulated high tensor. It leaves grouped contractions that never require that phase, other layouts, and compensated representations open.

| N | Necessary Q product | Tight recurrent byte floor | Difference streams only | Compact CKKS grant |
| ---: | ---: | ---: | ---: | ---: |
| 4096 | 54,406,890,479,464,104,412,433,397,459 | 1,026,048 | 927,744 | 719,872 |
| 8192 | 54,086,025,150,000,963,712,990,566,115 | 1,265,664 | 1,069,056 | 997,376 |

The first byte floor retains the frozen nine/five input frames and both outputs. The second grants all gains and offsets while retaining the 16 physically distinct difference panels as ordinary separate scalar streams, which cost eight/four input frames. Both use the generous `[42,54]` integer-width ceiling and omit later folds, keys, real noise, packing operations and normalization. The reviewer additionally recomputes the largest relaxed product below each CKKS byte budget from the width inequality and finds it strictly below the corresponding product floor. These are modeled wire limits on the stated layout, not native runtime or security comparisons.

Reproduced on Darwin ARM64 with Python 3.12.12 under the project CPU allocator. No native timed experiment was run.

```sh
python3.12 -B -S -m experiments.review_b329_release_anchor
```
