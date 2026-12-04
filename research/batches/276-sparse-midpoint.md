# Batch 276 · Bound carries under the sparse ModUp midpoint rule

A positive-weight sparse lift still has the symmetric carry
bound when the backend's two centering branches differ. Lean
checks that the extra unit allowed in the body magnitude does
not increase the integer carry. At weight 32 every ideal lifted
coordinate lies inside the B272 carry box. The bound begins with
the sparse-key phase after the low switch and ends before the
high return injects its error. [Frozen theorem](276-sparse-midpoint-spec.md) ·
[Lean proof](../../Mollu/AlignedTorus.lean) · [B272 scalar domain](272-fused-inverse-spec.md)

For odd `q`, stock sparse `ModUp` can turn the body residue
`(q−1)/2` into `−(q+1)/2`. The mask uses a strict comparison so
its largest magnitude stays `(q−1)/2`. A weight-`w` ternary
secret contributes exactly `w` signed mask entries to each
negacyclic coefficient. This gives the theorem's lifted-phase
hypothesis. Subtracting the symmetric principal representative
yields `2|z−r|≤(w+2)q−w<(w+2)q`. Since `w>0`, `q>0` and
`z−r=qk`, integer rounding gives `2|k|≤w+1`. The actual
backend's centering, trace, phase and noise operations remain
separate correspondence obligations.

At `q=17`, `w=1`, the body `−9` and lifted mask `−8` under
secret `1` give phase `−17` and carry `−1`. This violates the
symmetric lift premise and satisfies the new one. At `w=0`,
the body `−9` has symmetric residue `8` and carry `−1`, so the
positive-weight premise matters. The weight-32 bound is tight
in real negacyclic coefficient lifts. At `q=257` and degree 64
use `s=1+X+…+X^31`, mask constant 128, mask coefficients `−128`
at `X^(64−j)` for `j=1..31`, and body constant 16. The lifted
constant is `32·128+16=16q`, with principal residue zero.

The proof leaves the old symmetric theorem intact. The formal
check consumes the explicit ideal-phase relation. It makes no
claim about how a Go key switch changes the principal input,
nor uniform complex CKKS accuracy, secret exposure, or runtime.
[Independent review](../reviews/batch-276-independent.md)

The B276 native stage separately tests the before/after low switch,
untraced return, projected high Trace, and packed CtS on both
layouts. One realized H32 draw yields active carries in `[-3,3]`
on each arm and agrees with the trusted ideal coefficients within
`3.79e-9`. The native evidence ends at Q1 in the CtS output.
[Native phase and key receipts](276-sparse-bridge-native.md)

## Modulus feasibility for the next functional step

The B274/B276 N8192 probe uses Q0/Q1/Q2/P0. Even addition of
the least compatible new prime, 65,537, would put this retained
geometry over the ordinary 214-bit parameter-table reference.
At N16384, grant only Q0/Q1 as the high prefix and leave the
producer's Q2 behind after the Q0 handoff. A one-factor CtS
and the B272 model's 13 level-consuming operations after it
need at least 14 additional limbs when the Q1 output is retained.
Even the 14 smallest eligible N16384 primes give combined QP
size `log2(QP)≈444.0735` with the existing P0. The strict
`2^430` reference then permits at most `522451131083` for the
whole high auxiliary basis in this optimistic geometry. This
rules out carrying over the old auxiliary basis under that
screen. It does not establish that such small Q primes or a
compact P can support the required precision, or that a table
matching single-exposure sizes establishes security.
[B272 depth and ordering](272-fused-inverse.md) ·
[Ordinary ternary parameter table](https://cic.iacr.org/p/1/4/26/pdf#page=12)

```sh
python3.12 -B - <<'PY'
from itertools import count, islice
from math import prod
from experiments.projected_trace_storage_screen import prime64

q0, q1, p0 = 36028797017456641, 9007199253921793, 9007199252840449
assert all(q % 32768 == 1 and prime64(q) for q in (q0, q1, p0))
aux = list(islice((q for q in count(32769, 32768)
                   if q not in (q0, q1, p0) and prime64(q)), 14))
product = prod((q0, q1, *aux))
assert product * p0 > 2**444
assert (2**430-1) // product == 522451131083
PY
```
