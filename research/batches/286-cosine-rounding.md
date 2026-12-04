# Batch 286 · Coefficient quantization and an early giant rescale

The stock cosine error has two measured-scale mechanisms in the transparent B285 phase. The coefficient-only replay reduces the maximum mismatch with the native cosine from `0.0101683013` to `0.0058356114`. This misses the frozen `1e-4` and 90% attribution gates. The degree-64 phase replay includes both integer scalar encoding and every coefficient rescale and matches all recorded checkpoints through cosine within `5.06e-16`. [Frozen contract](286-cosine-rounding-spec.md) · [Replayed values and scalar words](../../benchmarks/batch-286-cosine-rounding.json)

## Integer multipliers and rescale attribution

Let `T=(F·q6·q7²·q8⁴)^(1/8)` and let `S_j` be the scale of the stored Chebyshev power `T_j`. Factoring at 16 and then at 8 gives four baby polynomials `B0` through `B3` in descending order. Their accumulator scales are `T·q9·q10·q11/(S16·S8)`, `T·q9·q10/S16`, `T·q9·q10/S8`, and `T·q9`. Each constant is encoded at its accumulator scale. The positive-degree multipliers encode `c·accumulator/S_j` by rounding to the nearest signed integer, with ties away from zero. Adjacent dyadics at 192 fractional bits certify each integer and its separation from the half-integer boundaries. The exact unrounded factorization reconstructs the archived degree-28 polynomial. [Pinned scalar codec](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/scaling.go#L10-L43) · [Exact replay](../../experiments/stories_b286_cosine_rounding.py)

The largest weighted coefficient-only contribution is `9.49003e-3` from `B2`. Its `T6` term alone contributes up to `9.41560e-3` on the archived samples. The integer multiplier is `−19`. The largest rescale effect comes from dividing the upper giant accumulator by `q10=1179649`, lowering its scale from about `512081860` to `434.097` before multiplication by `T16`. The other three drops contribute smaller maxima. Maxima are reported separately because their witnesses can differ and signed contributions can cancel.

| Coefficient rescale | Remaining power factors before the cosine | Maximum propagated complex error |
| --- | --- | ---: |
| Leading baby at q11 | `T8·T16` | `1.92260e-4` |
| Upper giant at q10 | `T16` | `5.81398e-3` |
| Lower baby at q10 | `T8` | `2.10879e-4` |
| Final drop at q9 | `1` | `8.04781e-6` |

The checker records the local coefficient residue `RN(c/q)−c/q` for each drop and propagates it through the remaining integer phase products and scale divisions. The four propagated residues sum exactly, coefficientwise, to the difference between the reconstructed cosine and the quantized-baby evaluation with exact division at those four drops. At one archived position the independent review gives an aggregate rescale error above `5.4e-3` even allowing cancellation. [Pinned giant operation order](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L193-L245) · [Pinned centered rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go#L101-L122)

Holding the reconstructed integer powers fixed, a separate
normalized evaluation expresses the four coefficient residuals
as exact rational vectors plus rational vectors divided by
the cosine scale. Adding the four rescale terms reconciles
the difference between the reconstructed cosine and ideal
scalar multipliers without a T6 surrogate. The maximum
complex discrepancy bound has a binary64 summary of
`0.00828836` with rounded scalar multipliers alone and
`0.01016831` with all four drops included. This fixed-power
comparison leaves power generation error separate.

## Transparent-ring correspondence

The B285 input has 32 physical slots, zero mask, and no arbitrary rotations or key transformations in the cosine. Encode its pinned 20 inputs and 12 trailing zeros in the subring with `Y=X^256` and `Y^64=−1`. The ring embedding preserves negacyclic products and signed coefficient lowering on this support. The checker uses the `5^j` selected roots and directed cosine bounds to resolve the input encoding integers. It checks centered phase headroom before the modeled rescale steps and checks the actual archived Q levels and scales through the cosine. The recorded checkpoints agree after decoding on all 20 observed slots. Native coefficient arrays are unavailable for a direct byte comparison. Error-bearing phases and relinearization outcomes under nonzero masks require separate evidence. [Native zero-mask trace](../../benchmarks/batch-285-scalar-trace-raw.json) · [Pinned encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/encoder.go#L305-L339)

The upper giant comes from `T8·drop_q11(B0)+B1` at Q10. The following stock `T16` lives at Q9 after consuming q10 in its own power construction. Delaying the giant drop would require its missing q10 limb. Keeping raw T16 at Q10 instead multiplies at scale `q10·S16`. With the same baby scales, one delayed drop then leaves a factor of q10 in the intended result scale. Lowering the baby target by q10 to compensate would put it near 434, below its input power scales and outside the stock guards. The priced B284 chain also exceeds its ordinary modulus screen if any new N16384 splitting limb is appended. Retain this diagnosis and the rejected schedule. A different polynomial or a jointly changed power and scale schedule needs a prospective cost and precision gate.

## Reproduction

The model ran with Python 3.12.12 on Darwin ARM64 using the pinned public archives. The specified accuracy thresholds use exact squared bounds. Printed binary64 summaries express the magnitudes of those bounds. This is a public transparent replay.

```sh
python3.12 -B -m experiments.stories_b286_cosine_rounding --verify \
  | diff - benchmarks/batch-286-cosine-rounding.json
```
