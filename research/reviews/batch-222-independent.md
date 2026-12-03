# Independent review of Batch 222

The carry cell argument holds for the 33 terms comprising
one body coefficient and at most 32 signed mask terms. The
odd P modulus rules out ties in nearest rounding of
`Mu_i/P`. Triangle inequality gives
`|v/M−k|≤1/6+33/(2M)=163/384` at M=64. The strict
margin leaves the unique nearest integer k. I checked the
written Lean statement against this derivation. It assumes
the aggregate rounding error and proves the strict cell.
The observed maximum raw B220 chart error,
578,012,129,166,054, is below the assumed P/6.
[Specification](../batches/222-carrier-carry-spec.md) ·
[Lean statement](../../Mollu/CarrierCarry.lean) ·
[B220 raw receipt](../../benchmarks/batch-220-protected-carrier-native.json)

At M=32, set `h=floor(P/64)`. The terms consisting of 17
copies of h+1 and 16 copies of −h give v=17, carry zero
and raw error 70,368,744,183,825. Replacing them by 17 copies
of floor(3P/64) and 16 copies of h gives the same v,
carry one and raw error 211,106,232,551,423. Both errors
satisfy the guard. Thus any map of that rounded sum
alone fails. The positive result is scoped to the dyadic
grid. A grid of 49 also passes an integer-margin argument
through `|v−49k|≤floor(49/6+33/2)=24` with a different
public division.

I realized all 1,815 plateau points independently by
distributing the rounded digits over 33 words and shifting
each source quantizer toward the required aggregate phase
by at most 127/256 of a cell. The reachable interval is
exactly the union of `64k+[-27,27]` for k from −16 to 16.
For each of the nine fields I also independently obtained
a collision in both available scalar residues with a single
public mask. For a coefficient-zero realization, place
the two 32-word vectors at mask coefficients `N−i` with
opposite signs, and use a zero body. The two all-positive
weight-32 secrets each select one disjoint block. The
negacyclic sign turns those mask coefficients back into
the signed terms of the witness. In field 1,249 the
arguments are −625 and 624, both reducing to 624, and
the unrounded phases both reduce to 11. The true error
residues differ, 10 versus 12. This concerns a scalar
function of the given two residues on an admissible
mask. It leaves richer protected inputs and restrictions
on the actual transported masks separate.
[Exact receipt](../../benchmarks/batch-222-carrier-carry.json)

The one-step polynomial difference has 1,782 distinct
roots over field 65,537. The prescribed values are
nonconstant, giving the degree floor 1,783. I independently
computed the top interpolation coefficients directly
using the barycentric denominators over that field.
The even degree 1,814 coefficient is zero and the degree
1,813 coefficient is 34,919, agreeing with the Newton
calculation. Hence the exact minimum degree on the full
tested domain is 1,813, requiring ordinary binary
multiplicative depth at least 11 from the supplied
single scalar. This result concerns the selected field
and universal scalar interface.

A public coefficient conversion can form the encrypted
torus phase of the six-bit remainder without the larger-field
polynomial. Extract the selected raw chart's P-limb
body and signed mask words. Map their rounded grid words
to multiples of `2^58` in the word-64 torus and add 32
in the body before scaling. Under the same signed ternary
receiver key the phase is exactly `2^58·((v+32) mod 64)`.
Returning that protected residue to the odd fields remains
the nontrivial step. A direct unsigned ordinary one-tap
negacyclic LUT violates the antipodal rule. Two signed
readouts `σ=(-1)^floor(r/32)` and `ℓ=σ(r mod 32)`
give `r=σℓ+16(1−σ)`, a concrete small control for a
priced native transport. The return must derive its keys
from the signed receiver secret and connect to the actual
correction operation. One extracted remainder can serve
several fields when their error has the same physical
P-limb phase. B220's field-specific chart lifts can yield
different phases. Their direct sharing requires a common
representative and a new check of the P/6 guard.

I reproduced the plateaus, narrower-grid and common-mask
counterexamples and the degree result under an ordinary
CPU lease using CPython 3.12.10 on macOS ARM64. The exact
archive replay passed.

```sh
python3.12 -B -m experiments.carrier_carry --verify
```
