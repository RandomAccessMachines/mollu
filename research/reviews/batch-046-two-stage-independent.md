# Batch 046 independent review of learned two-stage inference

Joint-basis BGV reproduced every checked hidden word and all ten released
integer logits. At width eight it used a smaller serialized key bank and
lower diagnostic complete latency than the qualifying fully split real
CKKS control. Both had identical request and response bytes at each
geometry. The strongest direct rebuttal is the second-stage noise
screen. BGV with the exact Q and P primes of the passing split CKKS
profile failed all 44 final checks despite exact hidden values.
Ordinary and partially split CKKS provide useful lower-bank controls
and failed the width-eight extrema gate in the measured windows.
[Frozen model](../batches/046-learned-two-stage.md) ·
[Encrypted protocol](../batches/046-encrypted-two-stage-protocol.md)

## Model and algebra

I reran pinned-archive training, exact score and interval replay, and
deterministic regeneration of the joint-basis certificate. The training
replay selected `(q,S,k) = (3,32,4)` and matched the complete archived
receipt. The quadratic second head predicted 1,612 of 1,797 held-out
labels, six more than the linear refit. The historical one-stage result
was 1,670 on a different input and fitting protocol. These counts assess
classifier utility separately from completing the encrypted workload.
The class-zero mixed fourth finite difference of −8 on pixel indices
0 and 8 witnesses total degree four for exact score release on the
quantized cube. It leaves open approximate and label-only circuits.
[Trained model and witness](../../benchmarks/batch-046-learned-two-stage-model.json)

The wrapped adjacent differences and a retained anchor are an invertible
public input representation. The Go path computes both weighted squares,
both reductions and both relinearizations on encrypted state. The first
reduction duplicates the centered hidden words at each feature position.
The second mask assigns output classes across those positions and uses
four rotations to sum the 16 hidden coordinates, including public zero
padding. The instrumented hidden comparison covers all used coordinates
and copies. The client releases every original logit individually.
These are two nonlinear stages of a trained classifier with public
weights and one decryption at release.
[Go model replay and evaluator](../../experiments/quantized/two_stage_digits_test.go)

For the joint layout the tenth encrypted output is the raw sum of the
original logits. The decoder restores its center and subtracts the
first nine previously decoded logits. The certificate uses signed
secants for convex quadratic terms and signed tangents for concave
terms. Substitution of the exact first-head polynomial gives a cyclic
optimization on the original public alphabet, which preserves the
dependence between hidden words. The replay bounds every transformed
centered integer by 71,877, leaving 1,851 integer units to the centered
limit for T = 147,457, and restores all 84 fixture outputs. This is an
exact bound on noiseless words and their signed lift conditional on
correct modular decryption. It leaves the second-stage phase error and
failure probability open.
[Joint basis and integer certificates](../../benchmarks/batch-046-joint-output-basis.json) ·
[Certificate checker](../../experiments/two_stage_joint_basis.py)

At N = 8,192, `188417 - 1 = 23*8192` supplies a plaintext ring with
4,096 slots in this Lattigo path. `147457 - 1 = 9*16384` supplies the
full 8,192. BGV divides width eight over two rows, giving four lanes
per row and a 4,096-slot period per row with one feature set. The
original BGV plaintext ring has only 2,048 slots per row. CI uses a
single row with eight lanes and an 8,192-slot period. This explains
the one-set capacity exclusion in the original width-eight receipts
and admission of the joint layout. For one, two and four feature
sets, the respective feature reduction lengths are six, five and
four rotations. All use four output-stage rotations.
[Go layout, capacity and rotation schedule](../../experiments/quantized/two_stage_digits_test.go)

## Independent receipt analysis

Every screen and timing receipt reviewed used the exact archive-file
SHA-256 `ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab`.
The joint certificate refers to that file and hashes to
`4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6`.
The source checks the joint certificate's parent hash, plaintext
modulus and output envelope, then checks released words against the
original fixture. Timing receipts carry the original model file digest,
profile names, exact realized primes, geometry and environment. A
separate runtime joint-certificate digest, executable digest and
schedule-provenance binding would strengthen future timing receipts.
[Go key, profile and receipt paths](../../experiments/quantized/two_stage_digits_test.go) ·
[CI key/decomposition construction](../../experiments/quantized/two_stage_ckks_test.go)

The surviving width-eight comparison has four fresh key blocks per
geometry, four timed batches per block, a separate hidden-extrema warmup
per arm and block, and first-arm order BGV, CI, CI, BGV. Raw coordinates
and correct rounded release pass for every warmup and timed batch. BGV
has zero hidden and output error in these observations. The table pools
the 16 samples per arm for each time median. The paired ratio uses the
median of the four ratios of the within-key median complete times.
Its range covers those four key blocks. The exact joint BGV and split
CI both use ciphertext levels 2 through 0, with the first stage
output at level 1. Times are diagnostic macOS ARM64/M1 Max results
with Go 1.25.2, `GOMAXPROCS=1`, `GOGC=100` and no eligible host
reservation. Held-out indices 32–63 overlap earlier exploratory CI
probes. They are held out from learning, with no independent claim
of profile-tuning holdout for this window.

| Feature sets | Complete ms, BGV / CI | Encrypted computation ms, BGV / CI | Paired complete ratio and block range | Serialized bank B, BGV / CI | Request + response B, either arm | CI maximum raw output error |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 15.296 / 18.008 | 13.937 / 16.445 | 0.8540 (0.8357–0.8548) | 7,342,262 / 12,061,910 | 524,956 | 0.17817 |
| 2 | 15.566 / 18.006 | 13.091 / 15.320 | 0.8704 (0.8623–0.8738) | 6,555,598 / 10,488,638 | 918,522 | 0.16752 |
| 4 | 17.129 / 19.280 | 12.376 / 14.398 | 0.8900 (0.8802–0.8962) | 5,768,934 / 8,915,366 | 1,705,654 | 0.17115 |

[Joint versus CI 206 raw timing](../../benchmarks/batch-046-joint-ci-ckks-206-split-rotation-m1max.json)

Complete time starts with the public quantizer and anchor transform for
image fixtures, includes packing, encoding, encryption, both server
stages, decryption and rounded release, and ends before the diagnostic
hidden decode or serialization. Extremal fixtures arrive already
quantized during warmup. Prepared weight masks, evaluation-key generation
and other setup have a separate clock. At one feature set, median setup
was 23.662 versus 26.626 ms, and median first-stage times were 9.750 versus
12.049 ms. Total allocated bytes in the timed-sample loop include
subsequent diagnostic work. RSS remains unmeasured. Each batch
serializes `m*393566 + 131390` bytes, where `m`
is the number of feature sets. A single setup bank followed by `k` such
batches costs `bank + k*(m*393566 + 131390)` serialized bytes under a
policy that sends the whole bank once. The one-set saving is 4,719,648
bank bytes, 39.13% of the fully split CI bank or 37.50% of one full
bank-plus-batch transfer. A warm reused bank gives equal application
wire volume. These are serialization totals. The experiment models
transport using byte counts and runs the service stages locally.
[Timing boundaries and byte counters](../../experiments/quantized/two_stage_digits_test.go)

The original-schedule geometry with one feature set and one query
passes under equal 7,342,262-byte banks. Across one, two and four feature
sets its BGV/CI paired ratios are 0.9340, 0.9208 and 0.9257. At width
eight the same ordinary CI profile has six failed warmups across the
twelve geometry/key observations and the original one-set BGV geometry
is excluded. A separately timed scale-invariant BGV two-drop profile
loses against split CI at all comparable geometries, with complete
paired ratios from 1.1572 to 1.7171 and wider batches losing as well.
These controls distinguish a profile-specific win from a BGV-wide claim.
[Equal-bank raw timing](../../benchmarks/batch-046-matched-bank-m1max.json) ·
[Scale-invariant comparison](../../benchmarks/batch-046-alternate-m1max.json)

The partially split CI profile passed its width-one screening. At width
eight it missed five out of twelve warmup gates. For one feature set the
errors in key blocks 1 and 2 were 0.35303 and 0.49044. For two sets, blocks
2 and 3 reached 0.26152 and 0.46354. For four sets, block 2 reached 0.25314.
All timed batches passed. The warmups are part of the frozen contract,
so the entire baseline geometry fails in each of these three cases.
Widths and samples under one key are repeated observations. A Go process
exit of zero means that the diagnostic runner wrote its receipt. A
comparison qualifies only if each required gate in the receipt passes.
[Partially split raw timing](../../benchmarks/batch-046-joint-ci-ckks-213-two-split-m1max.json)

The prospective holdout fixed both profiles, one feature set and width
eight before scoring archived test rows 64–95. I independently verified
the archive hash and row indices, recomputed all 32 sets of hidden and
final scores, and matched the file digest to the timing receipt. Exact
Q/P/T values, stage levels, rotations, serialized bank counts and
decomposition choices match the initial width-eight comparison. Four
fresh key blocks follow the same ABBA order and use the same extrema
warmups. All warmup and timed gates pass. Joint BGV again has zero error
and split CI has maximum raw output error 0.16646. Complete medians are
15.391 and 18.265 ms, with a paired median BGV/CI ratio of 0.84987 and
key-block ratios from 0.83411 to 0.86022. Encrypted computation medians
are 14.057 and 16.548 ms. Both request-plus-response totals are still
524,956 bytes. This independent input cohort reproduces the direction
of the initial difference under unchanged costs and gates. Its timing
also remains diagnostic under the same host-reservation policy.
[Fixed holdout fixture](../../benchmarks/batch-046-fresh-holdout.json) ·
[Fresh holdout raw timing](../../benchmarks/batch-046-fresh-holdout-m1max.json)

## Noise, security and prior art

The error screen rejected the one-prime N = 4,096 BGV profile at the
hidden stage on all 44 cases. Both QP ≈ 172 joint two-prime choices
preserved the hidden words and failed all 44 second-stage gates.
The QP ≈ 200 ordinary joint profile failed twice, also with exact
hidden words. With the exact Q and P primes of split CI 206, the
ordinary joint BGV control failed all 44 final gates and reached
maximum absolute error 324,481 with zero observed hidden error. The
passing joint BGV profile uses the realized primes
`Q=[36028797019389953,36028797019488257,36028797020209153]` and
`P=[70368744210433]`, total log₂(QP) about 211.000000001.
The passing split CI uses
`Q=[72057594038321153,72057594037370881,4503599627763713]` and
`P=[4398046150657]`, about 205.999999882. The matched-modulus negative
isolates a precision failure of the tested BGV profile. The surviving
timing compares two different realized parameter sets and semantic
contracts for the underlying encryption. Both meet the same integer
release contract on the recorded inputs.
[First profile screen](../../benchmarks/batch-046-first-screen-m1max.json) ·
[Joint profile screen](../../benchmarks/batch-046-joint-screen-m1max.json) ·
[Joint follow-up screen](../../benchmarks/batch-046-followup-screen-m1max.json) ·
[Matched-modulus screen](../../benchmarks/batch-046-matched-moduli-screen-m1max.json) ·
[Independent CI precision screen](batch-046-ci-profile-screen.md)

Exact integer inference and split rotation keys use stock Lattigo
primitives. Square-activation networks and high-occupancy feature-column
packing date to CryptoNets. Mollu already used joint score recovery in
Batch 041. This batch supplies the trained model's exact joint-output
envelope and a workload-specific deployment comparison. Concrete
security and uniform ciphertext correctness remain
open for these realized profiles. Symmetric encryption targets the
client secret. The evaluator receives related-secret Galois material and
the full relinearization key for the two linked stages. Smaller banks,
similar QP totals and the same coefficient count place different demands
on the base and conjugate-invariant rings and leave joint key exposure
unresolved. The algebraic certificate and its exhaustive integer
enclosure protect the message range, and the encrypted precision
evidence is sampled. This review replayed the Python checks and inspected
the Go source and receipts. Lean kernel checks, a fresh encrypted timing
run and backend refinement fall outside its execution record.
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.html) ·
[Batch 041 output recovery](../batches/041-joint-score-recovery.md) ·
[Pinned Lattigo release](https://github.com/tuneinsight/lattigo/tree/v6.2.0)

## Decision and reproduction

Retain the diagnostic result against the fully split CI control at
width eight and the exact matched-modulus failure. The next discriminating
control is an all-scalar feature-column layout for both schemes at high
occupancy. Put each feature across independently encrypted queries,
apply scalar weight multiplications and sums per hidden or output
column, and account for 64 input columns and ten output columns before
proposing a compaction. The straightforward deferred schedule squares
each shared input and hidden column once and relinearizes each of the
ten hidden and ten output sums at its stage's level. That schedule
trades rotation work for 74 squares and 20 relinearizations per batch.
This removes rotations from both controls under the same frozen model,
so the comparison can determine whether the bank and time differences
depend on first-layer slot rotation decomposition. Charge both
activation stages, fresh error budgets, setup, output release and all
transfer bytes at the same batch occupancy.

```sh
python3 -m experiments.two_stage_digits
VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -m experiments.two_stage_digits --archive .check/b040/optdigits.zip \
  --verify benchmarks/batch-046-learned-two-stage-model.json
python3 -m experiments.two_stage_joint_basis --generate \
  --verify benchmarks/batch-046-joint-output-basis.json
(
  cd experiments/quantized
  GOMAXPROCS=1 GOGC=100 MOLLU_TWO_STAGE_046_ONLY_QUERIES=8 \
    MOLLU_TWO_STAGE_046_COMPARE=bgv-211-joint-standard,ci-ckks-206-split-rotation \
    MOLLU_TWO_STAGE_046_TIMING=/tmp/mollu-046-joint-replay.json \
    go test -mod=readonly -p=1 -count=1 -run '^TestBatch046TwoStageTiming$' -v
)
```

Add `MOLLU_TWO_STAGE_046_FRESH_HOLDOUT=1` and
`MOLLU_TWO_STAGE_046_ONLY_PARTS=1` to the timing command to replay the
second cohort. Use a fresh receipt path for timing and independently check every
`accuracy_gate`, `warmup.passed` and `samples[*].passed` value. Fresh
keys and encryptions make numerical and timing observations stochastic.
The historical values are recoverable from the linked raw files by
grouping on `(queries, feature_sets, profile, key_block)`, and the paired
statistic above gives equal weight to each of the four blocks.
