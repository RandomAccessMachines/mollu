# Batch 222 · A shared six-bit residue can carry the correction

The rounded P-limb sum with a 64-point grid determines the
centering carry under the declared error guard. A 32-point grid
can give the same rounded sum for two different carries. The
recoverable carry does not descend to one scalar in any of the
nine existing fields, even if the same-field circuit knows the
unrounded sum modulo that field. One larger-field exact scalar
polynomial needs multiplicative depth at least 11 on the tested
domain. Close those two implementations. Keep the exact reduction
to a single protected six-bit remainder as the next algorithm gate.
[Frozen scope](222-carrier-carry-spec.md) ·
[Exact receipt](../../benchmarks/batch-222-carrier-carry.json)

## Centering rule

Use the raw chart phase `P J + η`. The P limb contains the error
phase, so its lifted coefficient is `z = Pk + η`. Center its body
and active signed mask contributions independently, then round
those 33 integers to the grid. If v is the new affine sum,
`|v/M−k| ≤ |η/P| + 33/(2M)`. At `M=64` with
`|η|≤P/6` the bound is exactly `163/384 < 1/2`.
Lean proves the corresponding strict integer cell under the
aggregate rounding premise. The maximum selected raw chart
error in B220 was 578,012,129,166,054, below P/6. That observation
motivates a conditional gate and gives no uniform bound.
[Lean guard](../../Mollu/CarrierCarry.lean) · [B220 measured phase](220-protected-carrier.md)

At `M=32` the two archived vectors use 32 active all-positive
ternary coefficients and one body contribution. Both produce
`v=17` while the required carries are zero and one. Both errors
are within P/6. The counterexample applies to any rule that sees
only the rounded sum on this domain.

## Two direct repairs fail

The exact oracle realizes every `64k+r`, `−16≤k≤16`,
`−27≤r≤27` using centered integer P-limb values. This
gives 1,815 distinct reachable points while holding the
same all-positive H32 secret for the plateau construction.
In the small-field collision tests the oracle uses a single
public body and mask and two admissible secrets.
The secrets select two disjoint 32-word pieces of the mask.
Each field has a collision in both `v mod t` and `z mod t`
with unequal true error residues. For field 1,249, the two
integer sums v are −625 and 624 and the true carries are
−10 and 10. The error residues are 10 and 12 under the
same available input residues. This does not estimate a
collision rate for native encrypted input.

In the larger field 65,537 all 1,815 inputs are distinct.
If F realizes the carry, `F(X+1)−F(X)` has 1,782 roots from
adjacent points within the constant plateaus. F is nonconstant.
For degree below the characteristic the difference has degree
one less than F and is nonzero. Thus any exact scalar
polynomial needs degree at least 1,783. Exact Newton interpolation
and reevaluation on all 1,815 inputs find minimum degree 1,813.
An independent barycentric coefficient calculation gives the
same coefficient 34,919 at that degree. The existing scalar
circuit degree bound gives depth at least 11 for exact binary
products with arbitrary public linear work. The claim concerns
this single scalar interface over the complete tested domain.
It leaves protected bit planes, additional inputs and
mask-specialized circuits open.
[Scalar degree bound](../../Mollu/RawSelectorDepth.lean)

## Decision

Let r be the six low bits of `v+32`. A protected copy of r
or its exact odd-field image gives
`k = (v+32−r)·64⁻¹ mod t`. With the existing encoded z this
reconstructs `η mod t`. The oracle checks all 16,335 outputs
from this composition. One r serves several destination fields
when they read the same physical P-limb phase. B220 uses distinct
centered integer charts, and both their phases and error words can
differ. Each distinct raw phase needs its own remainder unless a
common representation meets the same guard.

The P-limb sample itself yields an exact six-bit torus input. Map
each rounded word to its multiple of `2^58` and add 32 at the
body before that scaling. The resulting phase under the same
secret is `2^58 r` modulo `2^64`. On degree 512 the 64 addresses
are 16 coefficients apart in the double cover. One table can use
two disjoint taps for the antiperiodic functions
`σ=(-1)^floor(r/32)` and `ℓ=σ·(r mod 32)`.
The exact identity `r=σℓ+16(1−σ)` also holds in all the destination
fields. One signed tap and a fixed offset fail because the
antipodal sums differ. The oracle checks both taps and the
reconstruction. Native issuance, the two-tap lookup, multiplication
and odd-field output transport still need to be paid.

The remaining cost is evaluating and
transporting one protected six-bit remainder for each needed
coefficient, and paying the correction into a compatible gain
or weighted state. The material for the B220 receiver's
H32 secret is distinct from the projected binary address key.
The current serial rotor already exceeds the local work
budget. Require a packed producer and correction against B168
rather than adding a second serial bootstrap per field.
Exact error bootstrapping and comb packing are direct
references for the error-only approach, and BFV homomorphic
digit extraction is the comparison for packed manufacture
of the remainder. None of those mechanisms alone supplies
the QP interface or the joint-security argument.
[Chartier and Lemou, §§4–5](https://opencryptology.org/2026/2630.pdf) ·
[Li et al., §6](https://eprint.iacr.org/2025/022.pdf) ·
[Paid CKKS comparison](168-shared-weighted.md)

Only exact arithmetic and Lean ran for B222. The replay used
CPython 3.12.10. The carry theorem ran in Lean 4.29.1. The
support, bit transport, error, key and execution correspondence
of a protected correction remain open.

```sh
python3.12 -B -m experiments.carrier_carry --verify
source tools/lean-env.sh
lake env lean Mollu/CarrierCarry.lean
```
