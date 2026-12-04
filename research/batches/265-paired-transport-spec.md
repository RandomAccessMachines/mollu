# Batch 265 · Paired native transport of prepared residual and energy

Freeze this measurement after B264's accuracy pilot and before
timing or adding the stronger control below. The common workload
is the fixed 32-query, 64-feature Stories260K prepared residual
and first RMS statistic. The output is two ordinary serialized
ciphertexts that recover both states. Keep the levels, scales,
native serializer and complex 5e-4 gates from B264. The arms
exchange the same two logical states in different slot layouts.
The endpoint charges input and output frame transport in memory.
Upstream protected gain, inverse root, downstream layout
conversion and actual network transfer remain outside the endpoint.

A is B264's compact two-cut control with Gaussian-integer offset
handling and DuetFHE dual-lane square. B is the two-shard contraction
with the compact 32-query layout. C is the stronger shared-head
two-cut control. For C, encode two factor pairs with scales 2^24 and
2^25, and the two-channel offset O with scale 2^49. Form the two
relinearized products U and V. Share the head fold after
`U+iV + conj(U-iV) + 2O`. Doubling the result's scale metadata to
2^50 yields the two-channel residual z. Issue the original 2^51
residual using multiplication and scale-up by integer two.
For energy, compute `a=z+conj(z)` and `b=z-conj(z)`, and apply the
public monomial `M=X^(N/4)` with square i in the selected slots.
Multiply `a+M*b` by `a-M*b` after doubling their scale metadata to
2^51. Its represented signal is the two lane squares. Apply the
rescale, feature fold and chart from A. Include the actual C
transforms, key switches and integer operations. Before timing,
require two fresh independent correctness draws and the unchanged
complete gate in all three arms. Retain any failed numerical evidence.

All arms use the same N=8,192, exact B254 Q/P and compatible
realized union key bank per block. Each prepares the same logical
inputs within its layout and issues fresh ordinary symmetric
ciphertexts under that block's secret. Log the same public realized
relin-frame SHA-256 and fixture digest across each triple. Record
issuance and expanded/coefficient key geometry separately. Timed
arms reuse the union bank, encoder, evaluator and public
polynomials/constants. Distinguish cumulative allocated bytes and
actual serialization from process RSS.

Start the online clock before CKKS encode and symmetric encryption.
End it after both output frames have been serialized and opened as
ciphertexts. Charge request packing and reopening, all evaluation
operations, reply packing and reopening, and ordinary allocations.
The fixture, basis, key issuance, public tables and evaluator/codec
state exist before the clocks. Keep hashing, evaluation-key tracing,
numerical inspection and trusted decryption outside the interval.
Use one disjoint warmup per arm under that key before that block's
timed calls. Record wall and process CPU, cumulative allocated bytes,
GC and stage times. Read process allocation and usage counters outside
the wall interval. Use the fixed logical fixture throughout. Fresh key
entropy and execution-order blocking provide independent key draws.

Use 12 independent key blocks, in order ABC, BCA, CAB, ACB, CBA,
BAC repeated twice, with two requests per arm and key. Use one
process and the bound observer with `GOMAXPROCS=1`, `GOGC=100`,
and `GOMEMLIMIT=3000MiB`. Report the medians of 12 ratios of the
two-request B/A and B/C wall sums. Retain paired differences and
order strata. A practical latency win requires at least a 5%
decrease and a win in each key block against each control. Display
C/A for control attribution. Report native packets and allocation
differences independently of latency. Allow at most three started
attempts to replace predefined provenance or isolation failures.
Stop on the first eligible result or numerical failure. Retain
every attempted window.

[DuetFHE, §III-A](https://arxiv.org/html/2611.29350v2#S3.SS1) ·
[B264 compact control freeze](264-matched-paired-chunk-revision.md)
