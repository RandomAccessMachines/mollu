# Batch 098 independent review

I reproduced the archived replay byte for byte on macOS ARM64
with Python 3.12.10. A separate standard-library calculation
recomputed the rational envelope, reconstructed the entire
folded table, and evaluated the decoded errors of all 432
reused observations by Horner's rule. It recovered every
recorded margin and pass flag. [Exact receipt](../../benchmarks/batch-098-cubic-address-envelope.json)

## Approximation and signed support

For `y = 2(sigmoid(g)−1/2)`, repeated symbolic differentiation
using `y′ = (1−y²)/2` gives
`(2y−5y³+3y⁵)/4` for the fourth derivative of centered
sigmoid. Its absolute value is even in `y`. On each positive
interval the proposed bound separately encloses the three
nonnegative factors `|y|`, `1−y²`, and `|2−3y²|`.
Maximizing the scaled integer numerator over all 1,024 pieces
gives partition 407 and derivative bound
`72056074201785/562949953421312`.

The nodal product in `z = (g−c)²` is
`z²−5z/32+9/4096`. Comparing both endpoints of `[0,1/4]`
with the vertex at `5/64` gives maximum absolute value
`105/4096`, attained at `z=1/4`. The coefficient rounding
in the original table controls each local Taylor coefficient.
During the descending rounding pass, subtracting all already
rounded higher contributions leaves each local error within
`2^-18`. Over the larger radius `1/2`, their sum in absolute
value is bounded by `15/2^21`. The first clipped centers have
magnitude `97/8`, so a gap within `1/2` has magnitude at
least `93/8`. I independently recomputed the tail enclosure
`1/(Σ_{j=0}^{64}(93/8)^j/j!) ≈ 8.93978e-6`.
[Frozen table construction](../batches/097-interleaved-cubic-lookup.md) · [Wider interval specification](../batches/098-cubic-address-envelope.md)

If `|g|≤19` and `|g−c|≤1/2` with `c=(2j+1)/8`,
then `−78≤j≤77`. Independent signed quotient folding
recovers all 128 classes from the original fixture. The extra
cell −78 maps to positive cell 50 with the coefficient sign
negated. Its coarse addresses −624 through −617 all have
quotient −1 modulo 1,024. Their four interleaved addresses
`4r+ℓ`, `0≤ℓ<4`, likewise have quotient −1 modulo 4,096.
Both layouts return the negative clipped constant on that
additional interval. This is a table identity.
[Folded fixture](../../benchmarks/batch-097-interleaved-cubic-fixture.json)

## Retrospective result and limits

The interpolation, rounding, and tail claims are deterministic
for every clear gap in the stated interval under the selected
center condition. Applying those bounds to the attention
output uses the B089 finite gap discrepancy and head sensitivity.
Outward rounding on the `2^-40` grid bounds the archived
binary64 gap observation, and `611/200` exceeds the reported
finite sensitivity. The combined clear feature bound is
`4.564300445e-4`, leaving `4.356995548e-5`.
This composition inherits the archived numerical gap and value
model. A proof about the exact checkpoint beyond those inputs
would need its own forward-error and sensitivity bounds.
[B089 finite source](../../benchmarks/batch-089-two-token-lut.json)

Every reused observation satisfies the wider center-distance
condition, with draw maxima `0.3740234375` and
`0.3753259150071244`. The archived concentrated miss at
`model:478:375:2` in each of the four second-draw arms still
fails the original one-bin rule. All original replay flags
agree with the independent check. There were zero centered
output wraps in the reused observations. Only the degree-1,024
three-digit variant met the new residual margin in both draws.
Its sensitivity-weighted maxima were `2.75229e-5` and
`2.16352e-5`. These are the same encrypted executions
reassessed under a new analytical envelope.
[Original acceptance record](../../benchmarks/batch-097-interleaved-cubic-replay.json) · [Retrospective record](../../benchmarks/batch-098-cubic-address-envelope.json)

The margin allows a joint real cubic residual of at most
`1.42619e-5` per head under the finite sensitivity bound.
For the four pinned torus scales, summing the worst-case
absolute monomial gains over `|g|≤19` gives `8623/8`.
A uniform no-wrap residual of at most about `1.32315e-8`
per torus coefficient would therefore be sufficient if the
entire remaining margin were assigned to word extraction.
The evidence gives sampled joint residuals. A uniform
cryptographic bound would also need a guarantee for address
selection, correlated word errors and real phase wrapping.
The retained encrypted gap, both conversion paths, and the
CKKS output scale need separate error and cost allocations.
The archive records no newly acquired timing or security result
for the wider contract.

```sh
python3 -m experiments.stories_cubic_address_envelope \
  | diff - benchmarks/batch-098-cubic-address-envelope.json
```
