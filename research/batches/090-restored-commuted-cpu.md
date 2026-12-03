# Batch 090 paired CPU comparison of the restored commuted layer

Frozen on 2026-12-03 KST at `20a5af9` before Batch 088 target-ring
qualification. Run only after both Batch 088 arms pass qualification
bound to the identical compiled executable and source. Use the same
20- and 18-prime native schedules, one P, public fitted first layer,
N=32768 and ordinary output metadata. They have deliberately different
Q exposure. Keep security equivalence as a separate claim.
[Qualification](088-restored-commuted-layer.md)

Measure twelve pairs across four fresh independent secret draws. Use
timed tokens `(17,111,239)`, `(19,117,241)`, `(23,127,251)` and
`(29,131,257)` for draws zero to three. For warmup use 301, 302,
303 and 305, respectively, once per arm. The listed IDs are disjoint
from the B088 qualification. Within each pair encrypt the same
plaintext independently into each arm under the same realized
coefficient secret for that draw. Draw zero starts its first pair
with sequential. Reverse the start arm each draw and alternate the
start arm at every subsequent pair in that draw. Warm both arms in
the starting order, using the dedicated warmup token.

Measure the entire server evaluation from the received input ciphertext
to the ordinary completed output ciphertext, including both residuals.
Record monotonic wall time, process user/system CPU time, allocator
churn and GC count. Key issuance, operands, input encryption, response
codec and trusted all-slot checks are outside the timing bracket.
Run the trusted checks after both timings in each pair. Retain the
same `5e-4` full physical final error and original-model gates for
timed requests. Report paired per-request and per-draw CPU ratios,
wall ratios, order strata, distinct packet bytes, native serialized
keys, prepared payload and aggregate process RSS separately.

The descriptive pass target is at least 5% lower paired median
user-plus-system CPU, a favorable CPU median in at least three draws,
and no wall median regression. Require at least 5% lower key or wire
bytes with no increase in either. Treat a run without a cooperating
host reservation as diagnostic even when it meets these numerical
targets. Both layouts and all authorized test artifacts are local.
Independent steady-state loaded-bank RSS and security-normalized
comparisons are outside this campaign.

## Disposition

The actual B088 receipt has two failing commuted requests on token
128. The frozen timing gate rejected it. The prepared CPU runner
and strict replay remain available for this exact intervention. A
synthetic receipt exercised pair order, time accounting, accuracy
and qualification binding. These tests provide no measured latency.
[Independent gate exercise](../reviews/batch-090-independent.md)
