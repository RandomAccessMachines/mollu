# Batch 095 parity-factored CKKS gap control

Frozen 2026-12-03 KST at `1dfb36a` after deriving the schedule
and before generating its persistent replay. Hold the Batch 089
checkpoint, all 262,144 ordered pairs, per-head public radii,
archived degree-47 binary64 coefficients, finite `5e-4` output
gate and level-11 ordinary successor fixed. Starting after the
shared encrypted gap dot, use the normalized gap `x = g/R_h`,
replicated across the real slots of head h, and the unchanged
value difference `v = V_prev − V_cur` in the matching lanes. The
public `1/R_h` can be preabsorbed into the common unary gap features.
Keep the value mean, `W_O` and residual unchanged. The cut starts
at Q level 19 at ring degree 32768 and finishes the value product
at Q level 12. Its one-P singleton key geometry is the B089 model.
[Frozen gap and strongest archived fit](089-two-token-logit-lookup.md) · [Archived coefficients](../../benchmarks/batch-089-two-token-lut.json)

## Exact target

For an odd Chebyshev polynomial P of degree at most 47, derive
`P(x) = x R(2x²−1)` with R of degree at most 23. The coefficient
identities are over the rationals. Reconstruct the original
Chebyshev coefficients exactly for each archived head. Split
R in powers of `Y = T₈(2x²−1)` with three degree-at-most-seven
baby polynomials and independently reconstruct R by exact
Chebyshev multiplication. Also compute the exact coefficient
error from rounding each transformed coefficient once to
binary64. For `|x|≤1` use `|T_i(2x²−1)|≤1`, `|Y|≤1` and
the archived feature sensitivity to bound the resulting
change to the finite output. The semantic fit is shared
between both paths. Evaluator precision needs separate data.

## Frozen schedules and cost accounting

1. Keep the archived eager B089 schedule and its exact public
   cost record as a historical control.
2. Model the pinned Lattigo v6.2.0 polynomial-vector evaluator
   on the unfactored degree-47 odd fit with explicitly odd
   metadata and eager generation of the basis powers. Include
   its degree-two giant-step accumulation and relinearizations,
   then the value product. Record every multiplication and every
   relinearization at its active prefix.
3. Run the same source-level model on the dense degree-23 R at
   level 18. Charge the separate products for `z = 2x²−1` and
   `u = xv` at level 19, then `R(z)u` at level 13. Both inner
   plaintext coefficient multiplication and giant-slot sums
   retain their roles from the stock evaluator. Record the
   two drop levels and the product sources separately.
4. As an explicit arithmetic cross-check, factor R into the
   three blocks in `Y = T₈(z)`, use the balanced addition
   ladder for baby Chebyshev powers, then multiply the two
   nonconstant powers of Y by their aligned blocks. Compare
   immediate relinearization against summing these two raw
   degree-two outputs and relinearizing them once. Their
   level-14 output scales can be aligned by encoding each baby
   block at a scale inversely proportional to its corresponding
   giant-power scale. The value product finishes at level 12
   in both variants.

Count ciphertext products, public baby coefficient multiplications,
relinearization invocations and their expanded words separately.
A singleton one-P relinearization at level L charges
`2·32768·(L+1)·(L+2)` RNS words. The unchanged ingress dot,
W_O and suffix are outside this relative arithmetic proxy.
Both schedules use the same real packed representation and
relinearization family. The original dot at Q20 sets the
common bank cap. No new rotation key is required. Report the
Batch 089 hybrid's proxy against the best modeled native count.
Declare arithmetic tradeoffs separately from actual CPU,
allocation, resident memory, data exposure and security.
The experiment is a CPU-light, exact arithmetic replay.

Paterson–Stockmeyer is established, including Chebyshev
factorization for HE. The pinned evaluator's odd filtering,
addition split and giant-step relin policy are direct controls.
The explored change moves the odd factor onto the common value
product while redistributing the degree-23 remainder. It is
an application-specific schedule, with no novelty claim for
the algebra or polynomial evaluation technique.
[Paterson–Stockmeyer](https://doi.org/10.1137/0202007) · [Han–Ki §4.2](https://eprint.iacr.org/2019/688.pdf#page=18) · [Pinned evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go) · [Pinned power generation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/power_basis.go)

## Result

The identity follows from
`T_{2k+1}(x) + T_{2k−1}(x) = 2x T_k(2x²−1)` with
`T₁(x) = x`. Exact rational reconstruction recovers every
archived binary64 coefficient in all eight heads. The separate
`T₈` block expansion also recovers R in every head. The
maximum summed coefficient magnitude is below 4.748 in either
transformed representation. The exact output perturbation bound
from rounding the transformed coefficients to binary64 is below
`8.772e-16`, using 3.055 as a head sensitivity bound on the
archived roster. The shared fit's archived finite peak is
`2.09942e-4`. The real circuit therefore preserves its finite
gate within the recorded coefficient-conversion budget.
[Exact identities, coefficients, and rounding fractions](../../benchmarks/batch-095-factored-gap-control.json)

| Control | Ciphertext products | Relins | Public coefficient multiplications | Modeled gadget words |
| --- | ---: | ---: | ---: | ---: |
| Archived B089 eager P47 | 16 | 16 | 24 | 330,301,440 |
| Stock odd P47 | 14 | 12 | 24 | 247,595,008 |
| Stock R23 with value reassociation | 13 | 12 | 21 | 252,313,600 |
| Explicit eager R23 blocks | 13 | 13 | 21 | 268,042,240 |
| Explicit R23 blocks with merged raw products | 13 | 12 | 21 | 252,313,600 |

With eager basis generation, the stock odd control carries
degree-two terms through giant-step sums. It relinearizes
only two intermediate giant operands and the PS output. The
factored controls save one ciphertext product and three public
coefficient multiplications. Their two early products at Q19
move relinearization work to a higher prefix and make the
stock factored word proxy 1.91% larger than stock odd P47.
The separate eager factored plan is about 18.85% smaller than
the older eager control. The stock control's lower modeled
word count supersedes that comparison for the lookup screen.
Both frozen candidates have the same ingress key cap, and
this work compares no realized bank size changes.

The existing one-digit shared lookup proxy is now 86.92% of
the direct stock word model before conversions. Preserve the
direct stock path as the comparison arm. Keep the reassociated
path as a time-versus-relinearization tradeoff at matched
precision. The comparison leaves the hybrid's encrypted
precision, full bridge and CPU cost open.

An encrypted comparison can prepack the same per-head radii
and ordinary values under the same keys. Use Lattigo's
polynomial-vector mapping with explicitly odd P47 metadata,
and dense R23 metadata from the recorded coefficients. An
evaluator wrapper can count raw products, fused relins,
explicit relins, rescale calls and the active prefix of each
operation. Verify the ordinary level-11 ciphertext and its
`W_O` numerical gate on identical inputs before timing either
complete path. Include scale alignment, memory allocation,
and the common setup separately from the gate timer.

## Reproduction

The replay uses only the Python standard library and the
pinned Batch 089 receipt. It compares the source digest,
exact reconstructed coefficient bounds and all event charges.
The predecessor checkpoint is sufficient for a fresh fit
replay but unnecessary for verifying this identity at its
recorded coefficients.

```sh
python3 -m experiments.stories_factored_gap_control \
  --b089 benchmarks/batch-089-two-token-lut.json \
  --verify benchmarks/batch-095-factored-gap-control.json
```
