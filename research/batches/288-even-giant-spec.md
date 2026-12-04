# Batch 288 · Even Chebyshev giant split preflight

Frozen 2026-12-04 KST at `9286b7b` before evaluating the alternative
schedule. Keep the exact B268 degree-28 dyadic cosine and B284 Q/P
chain at F = 2²⁴. Let M = T·q9, with `T^8=F·q6·q7²·q8⁴`. The
terminal join must be at Q9 and scale M before the existing q9
rescale to Q8 at T. Preserve the three later double angles, the Q1
inverse at 2³³ and public transform gain. This screen changes the
cosine schedule alone.

For m = 12 and 14 define `P=A+T_m B`. For each term of degree
`j=m+ell>m` put `2*c_j` at degree ell in B and subtract `c_j` at
degree `|m−ell|` in A. Handle `j=m` by entering its coefficient
directly in B at degree zero. Check exact Chebyshev reconstruction,
including the corrections with ell greater than or equal to m.

Use the stock branch evaluator on A at target M and B at target
`M/S_m`, sharing identical precomputed powers. Screen the ordinary
degree-16 B at m=12 for actual level consumption. Test the level-saving
variant with `B≤14` and a separate integerized scalar
`MulThenAdd` from T16 at Q9. Its scale gate is `S16≤M/S_m`, with
strict inequality in this screen to avoid the fractional equality
promotion. With m=14 retain the full degree-14 branch. This includes
its T14 term. A branch or add at a lower level cannot acquire a limb
by retagging. Check the exact scale at the final join.

Use the following roster for the outer power. For m=12 use the stock
recurrence with `(7,5)`, the even `(8,4)` product, and a square of T6
formed by the even `(4,2)` product. For m=14 use the stock `(7,7)`
square and the even `(8,6)` product using the same even T6. Compute
`T_{a+b}=2T_a T_b−T_|a−b|`. Each power product lowers once by the
actual prime at the minimum input level. Model the integer scale
alignment when subtracting the correction and check which limb stays
available. Use the pinned stock planner for branch guards and
enumerate the reused power graph, branch products, relinearizations,
rescale calls, and maximum key demands. Count key material once per
compatible identity. Price the cosine boundary, with its unchanged
successor and shared B284 bank separate.

A candidate can proceed beyond this preflight only if both branch
guards, the top term if used, and the equal-scale Q9 join all pass.
Compare its operation count and the scale immediately after each
giant rescale against B286. If a candidate survives the structural
gate at comparable cost, the same transparent degree-64 arithmetic
on the twenty public inputs must precede a native execution. If all
fail structurally, stop and document the strongest scoped blocker.
Use exact rational eighth powers for guard decisions and label any
scale log or size summary by its modeled scope.

This tests particular Chebyshev schedules and budgets. Credit direct
Chebyshev long division and lazy BSGS as prior art. The preflight
changes no mathematical approximation and issues no cryptographic
material. [Chen, Chillotti, and Song, §4.3](https://yongsoosong.github.io/files/papers/improved_boot.pdf#page=14)
· [Lee et al., §5.2](https://opencryptology.org/2020/1549.pdf#page=17)

## Transparent test after the scale screen

The only structurally admitted row is the even `(8,6)` T14, with
five shared powers. Before replaying its phase, fix the B282 twenty
points and the B286 coefficient-ring encoder and zero-mask rules.
Evaluate each integerized stock branch, its realized centered
rescale sequence, the last outer multiply, q9 rescale, and the
three unchanged double angles. Apply the pinned F40 inverse using
ideal arithmetic to the resulting sine and retain the same absolute
complex final gate of `5e-4`. This diagnostic gives the candidate
an error-free inverse evaluator. Native inverse arithmetic would
give a different result and still requires its own test. A witnessed
miss here stops this fixed schedule before native implementation.
