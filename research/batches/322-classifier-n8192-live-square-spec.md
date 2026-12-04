# Batch 322 · Complete N8192 classifier transactions

Frozen on 2026-12-04 before compilation or measurement, from integrated
revision `262c7419e4e8e288f3e33782a661741bc2e865fd`. The hypothesis is
that the qualified smaller-message BGV path lowers complete CPU time
and actual framed bytes against the qualified N8192 CI-CKKS path.
The original full-message BGV path isolates the cost of the new codec.

## Arms and output contract

| Label | Qualified implementation | Ordered Q basis | Logical and physical message shape |
| --- | --- | --- | --- |
| A, `bgv_repeated` | B316 repeated-row BGV | `1125899906826241, 4773235761119233, 33538049, 33292289` | 4,096 independent values repeated across 8,192 ambient field positions |
| B, `bgv_sparse` | B321 smaller-message BGV | Same as A | 4,096 values embedded by `Y=X²` and released by full decryption, root-pair averaging and small decoding |
| C, `ci` | B319 qualified sparse CI-CKKS | `288230376150630401, 557057, 709405579511070721, 17592186175489, 12230197249` | 4,096 occupied real positions in the degree-8192 conjugate-invariant ring |

All three use full degree-8192 ciphertext arrays, 64 fresh symmetric
degree-one input ciphertexts, and empty P and evaluation-key banks.
Each arm creates its own private key. Preserve the native IID ternary
and truncated discrete Gaussian samplers, exact prime order and stage
scales, the native frame binding, and both established early drops.
The CI input scale is `27 * 2^37`. Its original-score prefix retains
two limbs and its separate unrescaled square retains three. The BGV
original scores retain Q0 and the live degree-eight square retains
two limbs over the original `T=147457` message field. The same
public trained classifier, two encrypted nonlinear layers, ten
original scores, and encrypted square of raw score zero minus raw
score one are required on all 4,096 independent queries.

Require every BGV hidden and original score, live contrast, and
square field value and delivered integer to match the reference.
Verify the redundant B316 row as a separate untimed diagnostic.
Require CI hidden, live and projected original scores, and contrast
to meet the existing 0.25 complex-unit and integer-rounding gates.
Preserve the exact projection coordinate check. The square must
be finite, strictly within 0.5 complex units and round to the
correct integer. Validate exact frame openings, layout, levels,
finite values and fresh key identities. Preserve the B319 public
guard on both input panels before a timed campaign. Published
qualification receipts and independent reviews must bind all
three realized profiles. A numerical refusal closes this campaign
for diagnosis.

## Execution and decision

Preload and fingerprint each public plan. Each arm pays fresh
private key and codec setup, normal materialization of the logical
features, actual encoding and encryption, all three tight frames
and their opening, both encrypted layers, the live encrypted
contrast and square, necessary projection, full decryption, and
trusted integer delivery of exactly 4,096 logical values per output.
Construct the repeated input row on the clock. Keep its duplicate
release checks, phase or hidden-state inspections, frame comparison
and receipt hashing outside the online span. Charge B321 embedding
and root averaging. Trusted output production and integer rounding
stay inside. Record stage and total wall time, process CPU,
cumulative allocations, GC counts, preparation and actual frame
bytes. This boundary measures serialization and local CPU. RSS,
network transit and production security are separate.

Each of 12 independent blocks executes A, B and C serially with
disjoint fresh B303 synthetic warmups before the corresponding
fresh B301 mixed requests. Every arm uses the same frozen public
input fixture for each of those purposes. The block order is
`ABC, ACB, BAC, BCA, CAB, CBA` repeated twice, giving 36 timed
transactions and 36 warmups. Record block, position, fixture digest,
and fresh client context and frame identities. Check the prepared
public plans before and after use. Use local CPU with
`GOMAXPROCS=1`, `GOGC=100`, and `GOMEMLIMIT=3000MiB`.
Keep the complete evaluation latency as the endpoint.

Bind the clean compiled source, binary, native qualifications, and
serial campaign to an exclusive local reservation, Prune hold and
existing CPU observer. Use a finite reservation wait of at most
30 seconds per attempt. Allow at most three started campaigns.
Replace only operational, provenance or isolation failures and
preserve every attempt. Stop at the first eligible, complete campaign
and stop on numerical refusal. Report incomplete or diagnostic
results with their actual disposition.

The primary contrast is B/C. A/C and B/A are prespecified secondary
contrasts. Report paired wall ratios and differences, medians,
quartiles, ranges, individual blocks and relative arm order, with
process CPU, allocation, preparation, stage and accuracy measures
alongside. A practical latency result requires a paired median
ratio at most 0.95 and a strictly faster numerator in every block.
A joint time and frame-size win also requires fewer actual tight
frame bytes. Equal byte counts are expected for B/A. Prefer a
different codec default only when that pair meets the latency rule.
Treat sampled output accuracy, independently replayed proofs and
ordinary-LWE parameter screens separately from concrete matched
security. The protocols use different ring structure, Q products
and output representations and measure a fixed learned classifier.

[B313 timing boundary](313-keyless-continued-client-spec.md) ·
[B316 qualification](316-bgv-sized-keep.md) ·
[B319 qualification](319-ci-n8192-native.md) ·
[B321 qualification](321-bgv-native-sparse.md)
