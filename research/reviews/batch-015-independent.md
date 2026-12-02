# Batch 015 independent review

The baseline review used clean Mollu `f84206694ab8c7b249b0f234cdc06ac77700c9f0`
and inspected Prune FHE `0459df852a094d827ea2e63e2bbabb1211dd5552` read-only.
I regenerated the two Batch 014 summaries byte for byte with their replay
scripts. The aggregate return matched the original on 16 observations across
four draws. Its median paired time ratio was 0.719195 against the strengthened
original bank and 1.107563 against one-P aggregate. The return-worker high
water fell from 203563008 to 74014720 bytes as loaded return coefficients fell
from 139460608 to 9961472 bytes. All four native one-P aggregate blocks were
faster on every paired observation. [Prior return samples](../../benchmarks/batch-014-sparse-return-lazy-baseline.json)

The Batch 014 grouped Trace ratio 0.855550 covers greedy exact 14 rows against
exact singleton at the same asymmetric basis. There were 12 observations and
three keys, with one pre-Trace ciphertext repeated per draw. Native and exact
nine-row paths reproduced the same failing ciphertexts. The true two-cycle
grouped replay exercised one draw and returned errors of about 7.605e−7 and
5.989e−7. The minimum-bound indexed layout passed the separate plan fixture.
The former timing did not measure indexed or compare against optimized native
one-P Trace. [Prior Trace samples](../../benchmarks/batch-014-trace-confirmation-m1-max.json) ·
[Separate indexed fixture](../../benchmarks/batch-014-trace-plans-m1-max.json)

## Key geometry derived independently

I derived the pinned BSGS dependencies from symbolic butterfly supports,
including conjugation and both halves of sparse repacking, before seeing
full-pipeline timings. The native suffix needs 19 distinct one-P rotations.
The union with native Trace has 25. The single overlap is Galois element
15873, or offset 128. The CtS repacking rotation and the initial StC factor
still need its one-P key in the grouped arm. The same Galois element in the
grouped Trace belongs to a distinct basis and row decomposition. The
application's one rotation is already in the suffix union. Galois element
1 occurred in the nominal starting inventory and the evaluator handles its
identity path without a key. [Independent geometry replay](../../experiments/replay_batch015_review.py) ·
[Pinned DFT implementation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go) ·
[Pinned Trace implementation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/inner_sum.go)

At the declared full Q prefix each native Galois entry uses 17 rows of 9 MiB
and each grouped Galois entry uses 14 rows of 9.5 MiB. Leaving the common suffix
at its existing full key levels gives a structural grouped-minus-native
increment of 7 · 133 − 6 · 153 + 0.5 = 13.5 MiB. This includes the changed
return row. Adding the common relinearization and low bridge yields 3988 MiB
native and 4001.5 MiB grouped. These are coefficients before serialization and
allocator overhead. The extra 0.5 MiB of return payload is unrelated to the
availability of a fresh direct row. Level-capped issuance for shared suffix
keys would be a different comparison. [Frozen arithmetic and partition](../batches/015-layout-selection.md)

Explicit grouped Trace coefficient scratch uses two Q polynomials for input
inverse and remainder, three QP polynomials for digit and accumulators, and
three Q ciphertexts for switched, rotated and normalized values. Those total
48.25 MiB. Group-specific coefficient and destination views alias the shared
arrays. Permutation indices, evaluator pools and other Go allocations fall
outside that coefficient count. Native Trace borrows backend buffers, so an
absent grouped-scratch field does not imply zero native scratch.

## Integer lowering

Before proof development I checked the frozen exact quotient statement's
nonzero lifted example independently. The wrapped products under the secret
are (211, 50) and (16, 11). The phase discrepancy is (442, 0), the error
numerator is (−26, 0), and the lowered phase and formula differ by (34, 0).
The finite indices guarantee at most one negacyclic fold. Component
congruences modulo P are hypotheses. The proof uses P≠0 for exact quotient
cancellation and no property of the centered interval. A positive coprime
basis, actual component centering and backend representation must be checked
separately to apply the result to the implementation. [Frozen target](../batches/015-sparse-return-lowering-spec.md) ·
[Lean integer statement](../../Mollu/SparseReturnLowering.lean)

## Layout pilot

I replayed the full-ring layout artifact at `3f3103c`. The two
pre-Trace fingerprints are distinct across key blocks and shared across
both layouts within a block. Paired order alternates, with each layout
leading twice. Every rotation needs ten shared and eight distinct
issued rows for the two candidates together. Both layouts use 14 of
those rows and the keep-Q schedule costs 304 limb transforms per
switch. The exact group products reproduce integer bit lengths
71, 63, 70 for contiguous and 66, 66, 67 for indexed. All pass the
sufficient product cap. [Frozen protocol](../batches/015-layout-selection.md)

The actual lift calls `bits.Div64` only when a centered magnitude
has a nonzero high word. For a hypothetical uniform digit modulo an
odd product D, the fraction of wide cases is
max(0, (D − (2⁶⁵−1))/D). This gives about 1.953 wide calls per target
across the three contiguous pairs and 1.500 for indexed. It leaves
branch predictability and the sequential masks out of the model. The
measured indexed/contiguous ratio was 1.000748 with range
0.998489–1.001761 and median paired difference +0.753 ms across the
four pairs. Neither layout obtained a practical timing advantage.
The largest complex errors were 6.327e−7 contiguous and 7.853e−7
indexed, both within 2e−4. Indexed advances through the frozen tie
rule. The tighter coefficient proxy did not obtain the smaller sampled
slot error. [Lift source](../../experiments/ckks/grouped_switch_test.go) ·
[Raw layout pilot](../../benchmarks/batch-015-layout-pilot-m1-max.json)

The public sufficient cap is 14167117463084754829312. The smallest
distinct triple product is 9906238806433599684216422401, larger than
the cap. Only Q indices 0–6 occur in an admissible pair, so a
full-prefix cap-valid partition has at most three pairs and needs
at least 14 rows. I enumerated 60 partitions attaining 14. The
selected layout minimizes the sum of exact digit products in that
set, with weights 221671675852201132046 indexed and
3546514760578751004686 contiguous. This is a public error proxy under
a common row-error envelope and a structural floor for this cap. It
allows no inference about every correct decomposition or online cost.
[Exact enumeration](../../experiments/replay_batch015_review.py)

## Source and guard audit

I compared the pilot source `3f3103c` with the confirmation runner and
checked that the worker semantics are unchanged. The issuer streams each
return's complete declared constituent set into a sum and serializes the
sum. The worker opens only the files named by its validated manifest.
It reads one aggregate of the compatible dimensions and checks every
file's bytes against its receipt. File reuse binds the realized material,
orientation, representation, groups and basis. The worker has no secret
key or use of the stock bootstrapping constructor. Actual consumed DFT
prefixes agree with the independent factor model. EvalMod's listed
interval is an upper envelope over its internal levels. Common one-P
entries retain the full provisioned Q and P levels. [Issuer and worker loading](../../experiments/ckks/minimal_pipeline_keys_test.go) ·
[Prepared suffix and stock regression](../../experiments/ckks/minimal_suffix_test.go)

The timed worker calls the second cycle with the actual first
projection. The cycle copies its given ciphertext and drops Q limbs
to level zero without a rescale. The report pairs both arms by the
same initial hash and records a chain through both projected outputs.
Trusted decryption checks the full complex error against one and
then two applications of the same clear projection. Those operations
are outside the timed worker. The runtime gate checks the new
observations before setting the acceptance field and rejects absent
stages, changed pairing, nonfinite errors, malformed metadata and
out-of-gate maximum complex error. Missing keys fail manifest checks
and required operations. [Fresh-data gate](../../experiments/ckks/minimal_pipeline_acceptance_test.go) ·
[Cycle and projection semantics](../../experiments/ckks/minimal_pipeline_test.go)

The worker reads the process RSS high-water mark after the last timed
evaluation and before any timed-sample fingerprinting or output
serialization. It includes setup, key loading, warmup, the online
buffers and the retained paired outputs. The key-only heap point
subtracts two post-GC snapshots around key loading. The broader heap
points include the evaluator and warmed pools. The OS keeps ordinary
filesystem caches, and the measured key loading includes streaming
hash verification. Stage timers are lightweight and common to both
arms. The whole online timer includes both copies, drops and
evaluations. [Timing and memory boundaries](../../experiments/ckks/minimal_pipeline_campaign_test.go) ·
[Frozen confirmation contract](../batches/015-full-pipeline.md)

## Security and prior art

The aggregate presented to the evaluator has one mask and a
convolution of its 17 or 14 primitive row errors. This is deterministic
postprocessing when the primitive rows were already issued, and a
different public transcript when the issuer publishes only the sum.
The low key still sends dense material under the sparse secret and
the return sends sparse material under the dense secret. Rotations
and relinearization expose related payloads. The basis log₂ sizes
from the exact primes are about 96.000002 for the low bridge,
838.000266 for one-P full Q and 857.585230 for the asymmetric full Q.
A bidder for a deployment comparison needs an appropriate analysis
of each transcript, including the fixed-weight dense and sparse
distributions and approximation-error access. The pinned Prune
adapter expects iid ternary coefficients and its full-context
estimator expects a dense-only bootstrap. This comparison leaves
that security obligation open. The exact one-P pilot parameters
were checked against `tools/lwe-screen.py` at the pinned sibling
revision. The adapter exited 1 because it requires independent uniform
ternary coefficients before it loads Sage. The default shell lacked
a `sage` command. Prune has a separate Sage environment under
`build/session-v2/estimator/sage` and a verified estimator checkout
`67e4e7d7f658b572128c22698a0fb6226e1e8358` beside it. That environment
supports Prune's applicable dense-only study. It leaves the fixed-weight
and joint transcript requirements here unchanged. [Pinned Prune estimator](https://github.com/RandomAccessMachines/prune-fhe/blob/0459df852a094d827ea2e63e2bbabb1211dd5552/security/estimate.py) ·
[Parameters and prior screening caveats](../literature/bridge-and-decomposition.md)

Sparse-secret encapsulation precedes this work and Poulpy documents
an earlier width-restricted single-row return in a different
representation. KLSS changes decomposition arithmetic and has
an independently reproduced stock fixture at different parameters.
This comparison tests a particular CKKS pipeline and workload.
The short-row selection, exact ring checks and key-union attribution
provide implementation evidence under those conditions. [Sparse-secret encapsulation](https://eprint.iacr.org/2022/024) ·
[Poulpy sparse return](https://www.poulpy.dev/docs/bootstrapping/#sparse-secret-encapsulation) ·
[KLSS](https://eprint.iacr.org/2023/413)

## Measurement isolation check

I observed the Prune checkpoint calibration command
`go test -v ./models/calibration -run ^TestExternalCheckpointSessionFeedback$ -count=1 -timeout=15m`
overlap the first frozen confirmation attempt. It started at 08:54:47 KST
on 2026-12-02. At the check its calibration process was using about one
core and more than 10 GiB RSS. This defeats the exclusive-timing premise
for that campaign. I independently replayed all eight attempted pair
records, both ciphertext chains and the manifests. The artifact's
functional gate passes. Its timing can guide diagnosis and belongs
outside the exclusive confirmation claim. The observed ratio median
was 0.962330. The static key geometry and deployment exposure are
unchanged by that contention.

A second attempt used the same compiled Go files and frozen protocol
with fresh cryptographic draws. Its wrapper observed a foreign Go
process and compiler at 09:02:32 KST and rejected the exclusive window.
I audited its eight paired outputs and found valid dependency closures,
matching compatible hashes and complete two-cycle metadata and errors.
Its grouped/native paired median was 0.962053. Both attempts place the
largest time change in Trace. The second median Trace difference was
−359.31 ms for two cycles and its return difference was +9.49 ms.
These timing values are diagnostic. [Initial attempted timing](../../benchmarks/batch-015-pipeline-overlap-m1-max.json) ·
[Second attempted timing](../../benchmarks/batch-015-pipeline-build-overlap-m1-max.json) ·
[Second window record](../../benchmarks/batch-015-build-overlap-window.json)

The pinned one-P gadget product runs 17 input Q inverse transforms,
17 · 18 digit forward transforms and 2 · (1+17) lowering transforms
per switch. The exact grouped path has 17 input inverse transforms,
14 · 19 − 17 forward transforms and 2 · (2+17) lowering transforms.
These source counts give 359 versus 304, with 306 versus 266
gadget products in limb units per component. The grouped path also
reduces active key coefficients from 153 to 133 MiB per rotation.
Together these differences motivate the measured Trace-stage
benefit. This comparison does not apportion the time between
transforms, exact lifting, reduction and key reads. [Pinned single-P branch](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) ·
[Grouped execution](../../experiments/ckks/grouped_prefix_test.go)

A third launch was stopped after the reviewer observed an overlapping
Prune lattice estimation process and the monitor saw an unrelated
calibration test. It did not emit a complete campaign. The sampled
window has exit 1. [Aborted window](../../benchmarks/batch-015-aborted-window.json)

I reproduced both complete diagnostic campaigns with Python 3.12.10.
The replayer independently derives the modulus products, groups,
one-P factor dependencies, role/level closure, shared key hashes,
paired inputs, chained state and output metadata. It checks observed
error summaries without re-running encryption. Mutating a pilot
artifact to remove a cycle, add a nonfinite error, exceed tolerance,
change the chain, remove a sample, drop a key or alter the realized
bridge digest was rejected. The fresh Go runner performs its
separate hard gate. [Independent diagnostic summary](../../benchmarks/batch-015-pipeline-diagnostic-review.json)

~~~sh
python3 experiments/replay_batch015_review.py --geometry \
  --layout benchmarks/batch-015-layout-pilot-m1-max.json \
  --diagnostic benchmarks/batch-015-pipeline-overlap-m1-max.json \
  --diagnostic benchmarks/batch-015-pipeline-build-overlap-m1-max.json \
  | diff - benchmarks/batch-015-pipeline-diagnostic-review.json
~~~
