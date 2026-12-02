# Independent review of Batch 039

Reviewed the frozen graph, C wrapper, archive patches, Go
comparator and three raw receipts. The active masks and phase
check use the same centered representative convention as the
five-bit oracle. Both public affines correctly apply the wrap
sign to the mask and body, and the biases affect only the body.
There is a clear 21-word cross-query counterexample. Exact
independent evaluation at full capacity agreed on 1,395 first
and 744 final retained positions for distinct rows.

The issued source has exactly 42 positive distinct positions
ending at or before 630. Fixed radix-four widths remove the
archive's variable gap lengths, and independently sampled
normal and tau rows remove secret-dependent template aliases.
The ordinary zero-displacement row is reused for its identical
public role. CSPRNG support and initialized buffers do not
establish source hardness or joint evaluation-key security. The
first affine can amplify input coefficient error (E) by eight.
Conditionally the rotation residual is bounded by
((H+1)/2+8E/2^{52}). A separate post-bootstrap error gate is
required for the second affine. The observed residuals stayed
within the signed table's window.

The independent wall ratios are 175.31 and 174.77. The process
CPU ratios corroborate the engineering rejection despite
separate unreserved runs. The original CKKS precision failure
is retained and excluded from the passing comparison. Matching
fixture hashes and output counts support common graph
semantics. The raised CKKS scale changes the modulus profile.
Process peaks include context, warmups, allocations and distinct
setup patterns. Neither the lower native ciphertext traffic nor
the faster native affines establishes a cheaper and faster
pipeline. The public release assumption and missing return
switch are material for encrypted continuation.

[Frozen protocol](../batches/039-batchboot-signed-halo.md) ·
[Replay commands and evidence](../decisions/batch-039.md)
