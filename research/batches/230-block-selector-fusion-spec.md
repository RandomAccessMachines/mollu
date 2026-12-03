# Batch 230 · Same-bank fusion of one B220 selector triple

Freeze 2026-12-04 KST from `0e6c953`. Use the actual pinned
ParamsUint2 `LWEKey` profile of B220, with 687 coordinates in 229
consecutive three-word one-hot-with-zero blocks. Reuse the three
existing binary GSW entries, the physical degree 512 receiver,
32 strands, ordered active `q,P` and auxiliary `R`. Keep B220's
public sign convention `M_i=X^(−a_i)`, and retain three sequential
same-bank CMux updates as the comparison. No cryptographic key draw
or native timing is scheduled in this batch. The small exact model
uses synthetic realized key rows with nonzero errors and has no
access to the archived private B220 key bits.
[B220 source and bank](220-protected-carrier.md)

At one block the candidate centers and extends the entering qP
components once. For each of the three entries apply the raw qPR
gadget contraction, shift and subtract that contraction, accumulate
all three contributions, then center and lower the sum once. Check
the actual raw phase and the exact integer error quotient with the
two combined lowering remainders. Show why the noiseless ideal is
the same as sequential CMux only on the declared block support.
Check all four legal bit patterns in a degree-4, rank-2 negacyclic
module at exact q=17, P=41, R=97. Fix three public exponents
`(+1,+3,−2)`, two key-error rows per selector, and a nonconstant
state in the executable. Include both a legal disagreement of the
realized noisy phases and a separate nonexclusive two-bit ideal
failure. Independently compare complete-ring monomial products to
logical strand routing, including signed wrap.

Price the all-nonzero 229-block schedule observed in the two
archived B220 rotor receipts. Report transformed limbs and
coefficient visits, pointwise products and adds by category, source-
major raw-sum scratch and monomial-table storage. Keep key bytes
fixed by material identity. Reductions in model arithmetic confer
no latency or precision guarantee. Treat public zero-digit savings
as a separate policy and retain the old single-update path on a
block with one nonzero public word in a later implementation.

A surviving model only earns one future paired encrypted test
through the unchanged B228 64-active and 448-padded output gate.
It must trace the new guarded chart residue, actual direct carry,
fused Trace, retained value and final complex/field contract without
reissuing an intermediate. Close this scope at the exact arithmetic
and cost decision. [B228 paid consumer](228-fused-constant-projection.md)
