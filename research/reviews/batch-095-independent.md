# Batch 095 independent review

The exact receipt reproduced. I independently expanded the eight
archived polynomials into rational monomial coefficients, divided
out the odd factor, and substituted `x² = (z+1)/2`. Triangular
conversion back to the Chebyshev basis recovered every rounded
coefficient in the receipt for R. Two ordinary rational polynomial
divisions by the monomial form of `T₈(z)` recovered the three
blocks. The exact coefficient L1 sums and rounding fractions
agreed for both representations. This checks the finite fit's
transformation and its coefficient-conversion bound.
[Archived fit](../../benchmarks/batch-089-two-token-lut.json) · [Exact replay](../../benchmarks/batch-095-factored-gap-control.json)

## Evaluator schedule

With `Lazy=false` on the power basis, the pinned odd-degree-47
plan computes eight degree-one Chebyshev powers. Their eager
relinearizations run at levels `19,18,17,16,15,18,17,17`.
Explicit odd metadata selects the odd baby coefficients. The
stock block width is eight, with ordered baby levels
`14,15,15,16,15,16`. Its first three giant products have
degree-one right operands. Their raw degree-two outputs land
at levels `14,15,15`. The T16 and T32 giant steps each have a
degree-two right operand at level 15 and relinearize it before
its rescale. The terminal raw sum is relinearized at 14 and
rescaled to 13. The following value multiplication relinearizes
at 13 and finishes at 12, leaving the declared W_O stage.
The source tests the right operand's degree at each giant
multiplication and the final operand's degree before the final
rescale.
[Pinned power generation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/power_basis.go#L80-L179) · [Pinned giant step](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L193-L250) · [Pinned output step](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L150-L160)

The degree-23 dense stock plan starts at 18 after the independent
T₂ and value-factor products at 19. Its leaves are at
`14,15,15`. The right operands at both giant steps remain
degree one, and the terminal PS and value relinearizations
again run at 14 and 13. The explicit plan's two giant products
can be added at degree two and level 14 if their scales and
ordinary slot layouts agree. The degree-two sum then needs a
single relinearization. Each removed level-14 gadget product
accounts for exactly 15,728,640 modeled words.
[Pinned addition](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L51-L64) · [Pinned relinearization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_evaluationkey.go#L109-L147)

| Plan | Ciphertext products | Relins | Public coefficient products | Modeled gadget words |
| --- | ---: | ---: | ---: | ---: |
| Stock odd P47 | 14 | 12 | 24 | 247,595,008 |
| Stock dense R23 | 13 | 12 | 21 | 252,313,600 |
| Explicit eager R23 | 13 | 13 | 21 | 268,042,240 |
| Explicit merged R23 | 13 | 12 | 21 | 252,313,600 |

For one P and no extra base-two digits, the switch traverses
`L+1` rows, two components, and `L+2` limbs at level L. I
recomputed all four sums using those dimensions and the archived
degree 32768. The largest common relinearization cap is carried
by the preceding Q20 dot. The lookup's optimistic
215,220,224 words are exactly `1642/1889`, or about 86.92%
of the stock odd model before conversions. This ratio compares
logical gadget-word quantities across both schemes. It leaves
rescaling, encoding, switching noise, CPU cycles, residency, and
joint security outside its evidence.
[Pinned one-P traversal](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go#L205-L308) · [Model boundary](../batches/095-factored-gap-control.md)

## Scale condition for an encrypted baseline

The level model needs a separate encrypted scale check. If the
Q19 input scale is exactly `2^34` as in the earlier B089
nominal model, `Q19 = 71468187649` sharply lowers the scale of
T₂ after the first rescale. Applying
`log₂(S_next) = 2 log₂(S) − log₂(Q_L)` to the archived Q
sequence gives the following power scales along the eager
squaring path. The corresponding factored path starts with
T₂ and reaches T₁₆ of that operand at the same low scale.

| Direct power | Output Q level | Modeled log₂ scale |
| --- | ---: | ---: |
| T₂ | 18 | 31.943418 |
| T₄ | 17 | 29.886181 |
| T₈ | 16 | 25.772973 |
| T₁₆ | 15 | 17.546540 |
| T₃₂ | 14 | 1.092486 |

The inherited nominal scale poses a precision risk at the final
power even though level accounting succeeds. With the same Q
sequence, an initial gap log₂ scale near `35.028360` would
place the final squared-power scale near `2^34` in this
model. A real comparison must price and validate that change
through the common gap ingress, value scale, polynomial
evaluation, and held-out output accuracy. Relinearizing after
rescale or changing the baby-power laziness are separate
schedules with their own error and cost behavior. The verified
stock count supplies a stronger comparison model and leaves
backend feasibility and optimality open.
[Pinned rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L471-L513) · [B089 nominal scale](../batches/089-two-token-logit-lookup.md)

## Replay

I ran the following exact offline check and compared its event
levels to the pinned source. The independent rational reconstruction
used the monomial recurrence `Tₙ = 2 x Tₙ₋₁ − Tₙ₋₂`,
binomial substitution for the odd quotient, monomial long division,
and a highest-degree-first solve back into Chebyshev coefficients.

```sh
python3 -m experiments.stories_factored_gap_control \
  --b089 benchmarks/batch-089-two-token-lut.json \
  --verify benchmarks/batch-095-factored-gap-control.json
```
