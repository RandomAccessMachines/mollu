# Batch 295 · A common stored first power on the real chart

Frozen before searching on 2026-12-04 KST. Use the
B291 F24 input scale and first prime. Let
a = (7·2¹⁰²)/(q0·q1), as in the unperturbed B272
real chart used by the B282 scalar input. Use carry 0
and the public energies −1+j/8192 for j = 0 through
32. The scalar input is a·e/18. Repeat it at every
slot. Model encoding as nearest-integer rounding of
the single constant coefficient at F, with ties away
from zero. Use the realized integer shift
round(−F/72), then the original rounded T2 square
and centered rescale by q13. Check headroom on the
selected chain. The clear target is 8/√(9+7e).

Find the lexicographically first pair of distinct
stored T1 words producing the same stored T2 word
and target-value intervals separated by more than
twice 5e-4. Use exact integer square-root brackets
for target intervals. The output contract includes
an absolute accuracy gate, and the safe decoder has
access only to the common stored T2 and deterministic
values constructed from it. If no pair exists, retain
that decision for this roster. A witness would reject
every deterministic decoder with that interface on
this declared transparent constant-input subset.

Also record the common observation midpoint for the
two ideal T2 values with arbitrary additive error at
most 2^-24 before any later deterministic stages, if
it satisfies the same exact pair. This is a separate
bounded-error model. It makes no assumption about
the law or feasibility of those residuals under real
masked ciphertexts. Signed T1 access, additional
representations, different lowering and other widths
remain outside both tests. The public oracle issues
no new key and supplies no timing or security claim.
