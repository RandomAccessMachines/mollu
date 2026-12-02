# Batch 069 single rescale after the orbit sum

Frozen on 2026-12-03 KST after Batch 067 stopped on an output
failure and before applying the new backend schedule. Use the
same five layouts, Q/P basis, input fixture and gates. The
diagonal control remains E′. In all four folded layouts
keep the product ciphertext at level six with scale
`2^34 q₆` through the entire orbit sum. Each completed
projection then takes one rescale to level five and scale
`2^34`. In the compact layout conjugate the second
product and add the aligned first product before folding. This
consumes two plaintext products and one rescale in total. The
two-shard layouts still consume two rescales across two outputs.
[Early protocol](067-single-query-trace-ffn.md) · [Archived early failure](../decisions/batch-067.md)

The ideal arithmetic is unchanged. In the early layout each
rotation-sum propagates errors at the low first-product scale.
A single post-fold rescale avoids summing rounded projection
terms and operates on the products at a larger scale. It
requires level-six keys for trace and the compact conjugation.
Carefully separate projected error, output error and cost. This
test does not identify the cause of the archived failure under
the failed attempt's unrecorded fresh randomness. Full
conditional precision under all masks and input values remains
open.

Keep first 16 calibration and first 16 held-out rows as
qualification, including the full physical orbit check. Test
the same 20 disjoint held-out timing rows grouped two per each of
ten fresh key draws. All five arms retain the common, full-rank
secret per block. Use the same disjoint warmups, order rotation and
reversal, accuracy tolerances, release metadata and complete
client-to-server scope. Audit actual key generation caps and
serialized sizes. Expected folded coefficient totals are
135,266,304 (split) and 134,742,016 (compact) versus the
diagonal's 231,735,296. The diagonal projection is the control
at the same cryptographic footprint and standard batched output.
[Frozen arms and exact row rules](067-single-query-trace-ffn.md#qualification-and-timing)

Run one qualification and time only if every arm qualifies.
Run a single timed campaign. Stop if any new output fails and
retain the first failing word. With no cooperative reservation,
the paired data are diagnostic. Report both matched representation
contrasts (coefficient versus slot at each fiber size) separately
from the comparison of the compact schedule versus standard
diagonal CKKS. A ≥5% paired median gain needs improvement in at
least eight of ten key blocks, and a useful joint gain needs
at least 5% lower serialized keys or wire, with no increase in
the other. A comparison
including network latency, complete transformer continuation,
uniform error, or joint key security would require separate
evidence. Any change to the work or gate after seeing the
measurements starts a separate experiment.
