# Batch 061 real CI-CKKS gated feed-forward block

Freeze on 2026-12-03 KST at `39033f9` before any encrypted observation.
Test the same checkpoint, degree-eight approximation, 512 fixture rows,
32-query request, and 64-coordinate release as Batch 056. The reference
is its blocked complex-step arm E′, rebuilt on the shared basis below.
The candidate uses the real slots of conjugate-invariant CKKS to carry
the two affine branches in one ciphertext through the gate polynomial.
[Batch 056](../decisions/batch-056.md) ·
[Kim and Song, §§3 and 4](https://eprint.iacr.org/2018/952)

## Slot map and exact arithmetic

Let `L = 8192` and let `s = 32` be the query stride.
Slot `j*s+r` in either half describes feature `j` of query `r`.
Duplicate the 64-feature inputs across all 256 features in each half.
The shared nonnegative cyclic feature offsets use 64 diagonals in one
affine map. Its first half carries `t=W1*x/5` and its second half
carries `U/8=W3*x/8`. The divisor 8 is public and fixed. The intended
active slot domain is `|t| ≤ 1` and `|U|/8 ≤ 1`. Check this bound
against the clear public fixture and preserve any violation as a failed
qualification of the frozen profile.

Define a half rotation by `rot_L(A)_i=A_(i+L mod 2L)`. For the
archived degree-eight real gate polynomial P, the product
`P([t,U/8])*rot_L([t,U/8])` has useful first half `P(t)*U/8`.
The second half is `P(U/8)*t`. Encode the down map with weights `8*W2`
in the first half and zero elsewhere. Each row of the release block
collects the four 64-feature blocks by rotations 2,048 and 4,096.
Those two shifts never cross halves for a released slot. The contract
specifies the first 2,048 slots as the 64 outputs of each of 32 queries.
Unused physical slots carry no prescribed output or privacy claim.
Verify this diagonal and reduction identity on a small exact dyadic
fixture before encrypted execution.

## Realized basis and schedule

Each ring stores 16,384 coefficients per limb. Use the order-65,536
compatible list below in both rings, with scale `Δ=2^34` and one P
prime. These are the first modulus from the pinned generator near
2^47, six near 2^34, and one near 2^52, in their frozen order.
All are distinct primes congruent to 1 modulo 65,536.

```text
Q = [140737488486401, 17179672577, 17180262401, 17179410433,
     17180393473, 17181442049, 17183014913]
P = [4503599627763713]
```

The standard ring packs 8,192 complex slots, and the CI ring packs
16,384 real slots. Generate independent symmetric keys using the
same backend sampler parameters. Match Q, P, coefficient rank,
degree, level, scale and released semantics. The two rings and
related-key transcripts have separate security obligations.

| Stage | Input level | Output level | Scale or action |
| --- | ---: | ---: | --- |
| Fused affine map | 6 | 5 | Diagonal scale `q6`, then rescale to Δ |
| First square `S=A²` | 5 | 4 | Rescale by `q5` |
| Raw fourth power `S²` | 4 | 3 | Rescale one branch to R and the exact-leading branch to `a6*S+a8*R` |
| Blocked polynomial `P(A)` | 3 | 2 | Add aligned lower terms, then rescale by `q3` |
| Half alignment | 5 | 2 | Rotate the saved affine result into a level-2 destination at Δ |
| Final gated product | 2 | 1 | Multiply by aligned input, then rescale by `q2` |
| Down map and block collapse | 1 | 0 | Diagonal scale `Δ*q1/Scale(gated)`, then rescale and collapse |

Use the Batch 054 real exact-leading blocked polynomial and public
nearest-even scalar alignment. The four products have the same
structure and five activation rescale calls as blocked real F.
For the half rotation, the pinned RLWE evaluator truncates both
operands to the minimum input and destination level and applies
the corresponding capped gadget key there. This consumes the
level-2 prefix directly without a copy of inactive limbs. The
half rotation replaces the need for early branch splitting in this
layout. The matched complex E′ control applies conjugation at level 1
for its real release. Account for both actual key inventories and
prepared diagonals.
[Blocked operators](056-matched-blocked-complex-ffn.md) ·
[Paterson and Stockmeyer](https://doi.org/10.1137/0202007) ·
[Pinned automorphism](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go)

## Qualification and stopping

Use the frozen Batch 054 encrypted fixture with SHA-256
`54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451`.
First check the small exact layout and small encrypted run. At full
rank use one freshly drawn key per arm to qualify all 256 calibration
and 256 held-out rows. Compare CI's affine, blocked polynomial,
aligned and gated slots to their clear stage coordinates and check
finite values, expected level, and scale. The maximum absolute
stage residual gate for each of those CI checkpoints is `5e-4`.
The stage gate is a sampled correspondence requirement.

Both arms must emit degree one at level zero, scale `2^34`, batched
NTT coefficients outside Montgomery form, and all 64 designated real
coordinates per request. Require maximum absolute correspondence
error at most `5e-4` for each arm against its own arithmetic reference.
Check the original-model limits of 5% aggregate and 15% worst-row
relative error on each split. Also record CI and E′ against the
same real gate polynomial to distinguish finite-step bias from
the CKKS backend residual. Require finite decoded values throughout.

This first receipt qualifies precision and records parameter, key
and wire geometry. Full-workload timing requires both arms to pass
and a separately frozen paired timing protocol. Include input
packing, encoding, encryption, native request and response codecs,
both transformations, activation, alignment or real extraction,
decryption and decoded release in the complete path. Charge
preparation, key issuance and trusted reference work outside the
online span. Separate combined process high-water marks from
key-bank bytes. A failure in the audited configuration closes this
comparator at the specified parameters.

Use Go 1.25.2 with Lattigo v6.2.0. Build outside the CPU window,
then run the correctness checks on one Go worker. Reuse the fixture
extraction from the archived Batch 054 replay. The following rebuild
uses fresh key and encryption entropy.
[Fixture replay](../decisions/batch-054.md#replay)

```sh
mkdir -p .check/b061
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/b061/quantized-ci.test)
ffn_sources=experiments/quantized
export MOLLU_STORIES_CI_SOURCE_SHA256="$(cat \
  "$ffn_sources"/stories_ffn_real_ci_test.go "$ffn_sources"/stories_ffn_ckks_test.go \
  "$ffn_sources"/stories_ffn_factored_test.go "$ffn_sources"/stories_ffn_blocked_eight_test.go \
  | shasum -a 256 | cut -d' ' -f1)"
GOMAXPROCS=1 .check/b061/quantized-ci.test -test.v \
  -test.run '^TestBatch061StoriesCI(ExactPacking|Small)$'
GOMAXPROCS=1 GOGC=100 MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b054/encrypted-fixture.json" \
  MOLLU_STORIES_CI_RECEIPT="$PWD/.check/b061/replay-qualification.json" \
  .check/b061/quantized-ci.test -test.v -test.run '^TestBatch061StoriesCI$'
```

## Accuracy qualification

Both arms passed the small tests and all 512 rows with independent
keys on an Apple M1 Max running Darwin 27.2.0 ARM64. The table shows
the 256 held-out rows. The correspondence error uses the reference
for each arm's actual arithmetic. The real-gate column additionally
compares both releases to the same real gate polynomial.
[Raw qualification](../../benchmarks/batch-061-stories-ffn-ci-qualification-m1max.json) ·
[Evaluator and exact layout check](../../experiments/quantized/stories_ffn_real_ci_test.go)

| Arm | Aggregate relative error | Worst row | Maximum correspondence error | Maximum difference to real gate |
| --- | ---: | ---: | ---: | ---: |
| Standard blocked complex E′ | 0.697639% | 7.157622% | 1.39713e-4 | 5.46210e-3 |
| CI late alignment | 0.638696% | 6.628038% | 1.27212e-4 | 1.27212e-4 |

The held-out normalized affine domain reached `|t|=0.8652263` and
`|U|/8=0.4326874`. Over all physical slots in the held-out requests,
the CI affine, aligned, polynomial and gated stages had maximum
residuals 4.188e-6, 4.475e-6, 5.261e-5 and 2.046e-5. The candidate
and control both returned a degree-one ciphertext at level zero and
scale 2^34. Their serialized request and reply total 2,097,884 bytes.

Both arms prepare 117,047,296 coefficient bytes for their public
diagonals. Each bank contains 26 Galois keys and one level-5
relinearization key. CI's serialized bank is 248,010,758 bytes versus
246,437,750 bytes for E′. The 1,573,008-byte increase is the move
from cap-1 conjugation to cap-2 half alignment. This establishes a
sampled accuracy and allocation comparison at the common parameter
basis. Comparative latency and per-arm process residency require
their respective measurement protocols.

The ordered qualification-source SHA-256 is
`ce78a419a8b6bb51d3847a8937c2a733f1f110ccfee22551ba46719bb729750a`.
The executable SHA-256 is
`2b82c878fbea2f86c00a8a4b5b4809ead1355a30e5d31b2d2628c9c1b664282d`.
