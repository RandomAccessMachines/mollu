# Batch 304 · First dense classifier request from a fresh client

Frozen on December 4, 2026 KST from
`deea1a4295b1c7a0cf5db3b710e525898fe67ebd`.
Compare B302 dense early-drop BGV (A) and the B303 qualified
dense CI-CKKS multiplier 96 (B). The prior native receipt digests
are `d46a7fb2ace2e73c1a5d165f54e13ad659f55c8245f31488dbc516368702e5a4`
and `8d57d1cfded77f61782d19ad5613e464aea150d4c585c5397e8a92727c1aad5e`.
Use the full 4,096 ordered B301 rows in both timed arms, including
the same 1,024 archived confirmation examples, 512 archived pilot
examples and 2,560 fixed synthetic symbol vectors. Its quantized
feature digest is
`4eb602d6db7bafa6e8e1df1143a5272ed960a9f1feca9462618e8e6a18b80619`.
The trained classifier retains both nonlinear layers and all
64 encrypted input feature columns and releases all ten scores.
Every request uses one client secret across its 4,096 queries.

Use N = 4,096, empty P and no evaluation keys in both arms. A
uses T = 147457, Q = (1125899906826241, 33538049, 33292289)
and input field scale one. B uses the conjugate-invariant
ring, Q = (288230376150876161, 8273921, 33538049) and
input scale 96 · 2^22. Preserve the existing ordinary drops to
degree two at Q1 and degree four at Q0, center reconstruction,
full-width codecs, and trained joint-head weights for A. Every
pre-round value in A must equal its original integer. Every
hidden and final score coordinate in B must have finite absolute
complex error at most 0.25. Every rounded score must equal the
original integer in both arms. Check archived confirmation, pilot
and synthetic errors separately. The tight, pre-agreed packet
descriptor produces actual request plus reply byte pairs of
6,553,632 + 1,280,032 in A and 6,946,848 + 1,484,832 in B.
Check same-run serialization and reloading with equal coefficients
and metadata and separate coefficient backing.

Outside the clock prepare one public layout and one serial
server workspace per arm. Record preparation time, allocated
bytes and before/after immutable plan digests. The preloaded
layout includes the request and reply frame descriptors, full-Q
client input and Q0 client release codec descriptors, and prepared
public weights. Allocate one new symmetric key, encryptor,
decryptor and each private encoder binding inside each request.
The Q0 decoder uses the same ring and dimensions with only
the surviving limb in both arms, and the key uses the original
full Q basis. Consume those plans serially. Start the clock
immediately before client construction. Include preparation of
the request from its quantized input rows, all encryption and
in-process tight packet pack/open, both encrypted layers with
their actual drops, reply pack/open, decryption, decoding,
centering and creation of the rounded score array. End after
the last score is in memory. Keep hidden decryption, correctness,
the extra comparisons, key-distinctness, fingerprinting, and
raw writing outside that clock. Record whole wall and process
CPU, stage wall, cumulative heap allocation and GC counts. The
cut excludes one-time public preparation, cold process startup,
network transfer and observed peak live memory.

Measure twelve paired blocks, alternating AB and BA six times.
Before each arm's one timed request run one full warmup transaction
with a fresh client on the distinct 4,096 B303 public calibration
rows, digest
`a4f661432a6df97386511b05bebe98beed83c1bb6190aeef8af713441f4b4854`.
No key can recur across the 24 warmups and 24 timed requests.
Record both categories, every failure, monotonic elapsed times
bound to observed wall intervals, and actual execution order.
The independent paired unit is one block, with the input
fixture held fixed and key entropy fresh. Confirm only the
complete exclusive observed campaign at GOMAXPROCS=1, GOGC=100
and GOMEMLIMIT=2200MiB. Allow at most three starts, replacing
only execution, provenance or isolation failures. Stop on the
first eligible complete observation or any numerical gate refusal.
No tuning after the freeze. An unreserved two-request same-source
smoke checks correctness only.

Compute the paired A/B median complete wall ratio and time
difference, paired process CPU, preparation and stage statistics,
and order strata. A practical joint win requires the eligible
median wall ratio at most 0.95, A faster in every paired block
and smaller actual tight packet volume. Keep failed targets and
allocator churn separate from memory residency. The claim applies
to the two-stage classifier on one preloaded CPU process under
the sampled input and key contract. Matched cryptographic
security, uniform decoded error, and Transformer inference
remain separate.
[B301 modeled contract](301-full-occupancy-bgv.md) ·
[B302 dense accuracy](302-dense-native.md) ·
[B303 selected CI scale](303-ci-scale-spec.md) ·
[B243 timing boundary](243-fresh-client-transaction-spec.md)
