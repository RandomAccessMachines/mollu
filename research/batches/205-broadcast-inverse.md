# Batch 205 · One inverse polynomial suffices in the clear consumer model

Using the unchanged B202 head-zero inverse in every slot preserves
the active clear inverse exactly. Its complex magnitude is at most
`6360333254583847/2^50` (about 5.649111) on the declared chart, below
the inactive cap of 8 used in B203. This admits a scalar representation
for the prepared shifts and corrections. The exact replay also rules
out an ordinary depth-two scalar inverse at the required intermediate
tolerance on six active inputs. [Frozen protocol](205-broadcast-inverse-spec.md) ·
[Exact receipt](../../benchmarks/batch-205-broadcast-inverse.json)

The magnitude calculation expands the archived binary64 coefficients
as exact rationals. It bounds the real interval with degree-eight
Bernstein coefficients on 32 equal subintervals. Integrating a
monomial derivative bound along each imaginary segment adds at most
0.022593 for `|Im x| ≤ 1/1024`. The chart bound includes outward rounding
to a rational with denominator `2^50`. The same polynomial matches its
archived active evaluation on every fit and held-out row. In the ideal
consumer equation gamma is zero off head zero, so the changed inverse
leaves the released arithmetic unchanged on those rows. Backend
scalar additions, encoded gamma leakage and encrypted rounding still
require differential checks. [Exact implementation](../../experiments/broadcast_inverse_screen.py) ·
[Independent review](../reviews/batch-205-independent.md)

Four scalar root shifts and four scalar quadratic corrections would
replace four Q10 and four Q9 vector plaintext operands at degree
32,768. This removes 22,020,096 B of modeled prepared coefficient
payload and keeps the eight additions and the three product levels.
The amount exceeds the 21,495,808 B prepared-payload increase measured
as coefficient geometry in B203. This batch measured no runtime, heap,
or serialized deployment footprint for the scalar path. Its baseline
is the sampled native B203 vector path. [B203 result](203-consumer-rms.md)

The six distinct head-zero energy nodes give an exact fifth divided
difference. Normalizing its action by the sum of absolute weights
gives a lower bound of 0.00306774411194 on the worst inverse error of
every degree-at-most-four polynomial on those nodes. A single-input
scalar circuit with two sequential ordinary ciphertext multiplication
layers has degree at most four. This exceeds the `5e-4` intermediate
inverse gate against the archived P15 values. A downstream-only
contract, a different representation, and a gate with different
arithmetic remain open.

```sh
set -o pipefail
python3 -B -m experiments.broadcast_inverse_screen \
  | diff - benchmarks/batch-205-broadcast-inverse.json
```
