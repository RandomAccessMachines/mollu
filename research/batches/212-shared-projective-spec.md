# Batch 212 · One projective denominator across eight heads

Frozen 2026-12-04 KST from `a503a791ca4b8245cd89578beba7e7821da9b382`.
Use B193's pinned Stories260K checkpoint, exact F40 gaps, F13 value
encoding, public permutation and roster exclusions. Use its unchanged
absolute projection gate of `1/2000`. Start with the same selected
equations and hold out the same next 128 positions before exclusions.
Keep held-out and archived B132/B170 packets out of coefficient search.
Fit at most six times, adding up to 256 worst omitted feature equations
from the original training pool each time. Stop early when no omitted
component breaches the gate or when a verified rejection is available.
[B193 degree bound](193-weighted-depth-five.md)

For the normalized head gaps `x_h`, put
`s = sum_h(x_h²)/8` and `D = 1 + beta*s` with `|beta| <= 1/4`.
The single shared denominator is in `[3/4,5/4]` throughout the
declared head box. Fit the numerator
`D*M + sum_h d_h [A_h(x_h)+s B_h(x_h)]`, where `d_h` is the F13
difference, `M` is the head-summed F14 mean, and `A_h,B_h` are
independent odd polynomials of degree at most 31 and 15.
Unlike independent Padé denominators, this representation pays
for one shared denominator after the whole head fold. Unlike
B193's independent odd polynomials, it contains an encrypted
cross-head statistic. No token ID or secret-dependent choice
is needed to evaluate its fitted coefficients.
[B194 projective Padé](194-projective-pade.md) ·
[B170 RMS domain](170-projected-residual-rms.md) ·
[THOR normalize-and-square comparison](https://eprint.iacr.org/2024/1881.pdf#page=9)

Use the conditioned Chebyshev coordinates at B193's originally
selected extrema, keeping `s` in the original radius coordinates.
Bound each fitted Chebyshev coefficient by 1024 in this conditioning
basis. This cap limits the search to a declared operand profile.
Minimize numerator slack at the fixed output tolerance using linear
inequalities. For signed rows with target minus mean `b`, the
inequality is `sign*(sum d(A+sB)-bD)-D/2000 <= slack`.
Verify positive slack using outward rounded rational entries and
nonnegative solver dual weights with exact binary64 interpretation.
For zero or negative slack, check the fixed coefficients on the
complete public training and held-out packets. Record exact
rational evaluations of the largest observed residuals and classify
the full scan as numerical unless an enclosure is supplied.
On B170's declared public rows, test both the projection gate and
the energy of `W = numerator + D*skip` against the original RMS
interval, with the existing epsilon term multiplied by `D²`.

For the operation model, write `A=L+T16*H` with degree-15 odd
`L,H`, after a linear coefficient change in the same variable.
Use the shared weighted babies and three quadratic-power levels
from B193. Multiply `(T16-i*s)*(H+i*B)` and use its real component
with `L`. The paid path must provision and charge the three head
rotations at the Q level where the shared statistic is needed,
real extraction, complex alignment, and carrying the mean and
skip into the product. Check the exact complex identity on small
integer cases. These are arithmetic counts, with CKKS scaling
and key identities modeled separately. The hybrid alternative
would need an actual paired-field real extraction and encrypted
scale alignment. Use the paid B168 terminal control and B171
normalized control. Progress requires a passing fixed fit, a
compatible output interval and a competitive paid schedule
before constructing a native comparator.

## Layout clarification after the first solver run

B168 uses both quadratures of every complex slot for two independent
value features. Packing `H+iB` into the same slot is free only when
the weighted branches are real. It cannot be charged as a 14-product
matched B168 circuit. A full-throughput schedule without branch
packing spends three merges each for `L,H,B`, two final branch
products, six shared weighted babies and powers, and one dot
product. This gives 18 products at the same ideal depth, without
the added conjugation. A real-only variant gives the 14-product
count at half the value capacity per ring. B177 has two physical
replicas, so a later layout may separate the branches there if it
pays replica masks and the final replica fold. This clarification
keeps the fitting and rejection gates unchanged.
