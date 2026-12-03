# Independent review of Batches 212 and 213

I checked the frozen equal-square model `25cb03a` and the separately frozen raw-square and quartic profiles `5d9d08c` against writer `767cb7b`. On macOS ARM64 and CPython 3.12.10 both the archive replay and the full checkpoint-backed witness binding passed. The latter ran under one ordinary CPU lease `bf4ba5fe-b5b1-467b-9cc7-e9afe4def277` using the pinned Stories260K SHA-256 `b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696`. I did not run an LP solver or an encrypted kernel. [B212 specification](../batches/212-shared-projective-spec.md) · [B213 specification](../batches/213-projective-statistics-spec.md)

```sh
env VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --offline --no-project --python 3.12.10 --with-requirements requirements.txt \
  python -B -m experiments.shared_projective_attention --verify \
  --check-model /path/to/stories260K.bin
```

The signed inequality is correctly `sign (N−bD)−gate·D ≤ 0`, where `N` excludes the mean, `b` is target minus mean, and `D=1+βs`. The coefficient of β is `−(sign·b+gate)s`. Combining the exact positive binary64 weights yields a lower bound on the greatest signed slack, since the weighted average cannot exceed that slack. The sum of column residuals times their caps bounds the combined left-hand side in either sign. Every `s` on the declared head box lies in `[0,1]`, so `0<D≤5/4`. A positive slack `δ` implies a component error of at least `gate+4δ/5` at one recorded witness row. The comparison needs no LP optimality assumption.

An independent verifier evaluated Chebyshev coordinates as exact integer recurrences with denominators `conditioning^n`, summed the weighted columns directly as rationals, and avoided the author's Q64 enclosure. All supplied weights were positive. Each `|gap|` fit the conditioned basis as well as the stated public head box. The lower floors are slightly above the author's outward-rounded floors as expected.

| Profile | Dual rows | Independent output bound | Independent Q60 floor | Archived outward Q60 floor |
| --- | ---: | ---: | ---: | ---: |
| Equal square | 192 | 0.0005154656671270187 | 594291452517254 | 594291452512361 |
| Raw square | 192 | 0.0005166065239764268 | 595606770912615 | 595606770907650 |
| Equal quartic | 191 | 0.0005161649944965124 | 595097722080303 | 595097722075387 |

The decision uses the unchanged `0.0005` gate. The declared `1024` cap applies to every conditioned Chebyshev coefficient, with a separate quarter bound on β. The certificate covers these three fixed bounded function families on their finite real-valued binary64 reference rows. It establishes no claim for all coefficient scales, other shared statistics or CKKS rounding. No held-out or RMS candidate execution was necessary once the exact training witnesses rejected. [Equal-square receipt](../../benchmarks/batch-212-shared-projective.json) · [Raw-square receipt](../../benchmarks/batch-213-projective-raw-square.json) · [Quartic receipt](../../benchmarks/batch-213-projective-equal-quartic.json)

For the declared evaluator, four even powers and two value-weighted baby terms are shared, three odd degree-15 branches each take three merges, and the terminal products and encrypted dot add three. That gives 18 ideal ciphertext products. A public addition of `βM` to the `B` branch can carry the mean in the same statistic multiplication if scales align. The identity extracting `T16 H+sB` from one complex product assumes real `H,B`. B168 uses both quadratures for distinct features in the occupied complex panels. Applying only a real extraction would discard one target component and mix in the other branch. Fourteen products belongs to the half-capacity real-panel model. The quoted 52,433,750 B full-panel bank is a cap model, with 64,493,158 B the measured B168 key wire. Neither the new bank, CKKS scale schedule, nor the algebraic route's successor was executed. [B168 implementation evidence](../batches/168-shared-weighted.md)
