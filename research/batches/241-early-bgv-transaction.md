# Batch 241 · Early-drop BGV wins on the prepared classifier transaction

The early-drop BGV path met the frozen joint speed-and-wire rule
against packed standard CKKS on a complete trained two-stage
classifier. It was **12.70% faster in the paired median**, won
**all twelve independent key blocks**, and sent **434,176 fewer
bytes (5.99%)** per 512-query transaction. All 108 checked batches
passed the original output contract. These measurements cover
client quantization and encryption, both encrypted layers, both
tight frames, and decoded integer score release, after initial
key and public-plan preparation.
[Frozen specification](241-early-bgv-transaction-spec.md) ·
[Observed campaign and summary](../../benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d) ·
[Independent review](../reviews/batch-241-independent.md)

| Complete transaction, 512 queries | Median wall | Median process CPU | Actual tight wire | Median allocated bytes | Median setup wall |
| --- | ---: | ---: | ---: | ---: | ---: |
| A. Late-drop BGV | 31.130 ms | 31.095 ms | 8,303,680 B | 33,115,368 B | 12.344 ms |
| B. Packed standard CKKS | 48.331 ms | 48.328 ms | 7,243,840 B | 43,050,820 B | 3.165 ms |
| C. Early-drop packed BGV | 42.065 ms | 42.086 ms | 6,809,664 B | 39,893,072 B | 16.199 ms |

Each arm passes 36 batches with both stages checked. A and C
release all 184,320 scores per arm exactly. B's largest component
and paired complex errors are 0.070580 and 0.085742 against 0.25.
The frozen comparison uses each block's sum of two held-out times.
C/B wall ratios lie in [0.84609, 0.88809], with median 0.873011 and
first and third quartiles 0.86296 and 0.87766. The median absolute
difference is −12.391 ms per two transactions. The paired median
CPU ratio is 0.873335. C-first and B-first wall strata give 0.87448
and 0.86768, respectively. These quartiles describe the observed
blocks. The timed observations reuse one key within each block.

Against A, C is 35.80% slower in the paired wall median while
saving 1,494,016 B per transaction. A stays the lower-latency
choice among these ready plans when wire is secondary. A remains
1,059,840 B larger on wire than B, despite an eligible paired wall
ratio of 0.642823. B239's earlier three-arm diagnostic remains
ineligible after its real-CKKS release failures. [B239](239-classifier-transaction.md)

## Mechanism and scope

C keeps the exact same trained classifier and field as A. It drops
the last 25-bit prime in the degree-two hidden state before the
second square, and then drops the other 25-bit prime after the
degree-four output computation. The cheaper surviving basis and
the observed lower phase magnitudes admit the width-eight reply.
In B240's two fresh holdout keys, centered final phases had no
off-coset field corrections and no wraps in the pack. Eight times
the largest observed absolute phase coefficient is
71,831,020,964,688, below the actual centered half-prime
562,949,953,413,120. The two-prime early alternative failed even
before packing. B237's unchanged late-drop profile failed wide
packing because of new centered wraps in the sum. [B240](240-bgv-early-drop.md) ·
[B237 exact attribution](237-bgv-packed-phase.md)

Lean's `normalized_lower_phase` composes realized component
quotients into the phase identity, including the retained remainder
terms. `centered_decode_exact_iff` states when the removed multiple
of the ciphertext modulus changes the field residue. Native exact
comparisons exercise both identities with actual phases and output
representatives. A uniform bound for the realized secret and error
law still requires separate evidence. The mechanism combines
established BGV modulus switching and same-key coefficient-module
packing. The contribution is the placement, parameter selection,
and observed full classifier cost at a fixed release contract.
[BGV modulus switching, §§3–4](https://eprint.iacr.org/2011/277.pdf) ·
[Lowering proof](../../Mollu/KeylessColumns.lean) ·
[Centered decoding proof](../../Mollu/BGVDecode.lean)

B and C both emit two replies. The request accounts for 393,216 B
of C's saving and the reply for 40,960 B. Across the 24 timed
transactions, C emits 163,431,936 B, compared with B's
173,852,160 B. Cumulative wire is measured from in-process frames.
Encoding and encryption (17.707 vs 20.763 ms) and the first layer
(10.179 vs 13.416 ms) account for most of the timed difference.
Allocation volume is measured for the entire transaction. Per-arm
resident peak and network time remain open. Each arm has an empty
evaluation-key bank. Ordered Q differs. The separate pinned
ordinary-LWE analysis estimates higher completed attack costs
for early BGV and leaves hybrid-dual and matched security open.
[Ordinary-LWE screen](../reviews/batch-241-lwe-screen.md)

**Setup sensitivity.** On the exploratory setup-plus-two accounting,
C/B's median is 1.007881 and C wins four blocks. Using each block's
observed mean transaction saving as a constant projects strict
break-even after two or three transactions. This is a projection.
The higher per-key setup motivates measuring a shared immutable
public plan with fresh client contexts in both schemes.

## Reproduce

Clean compiled source `3e0adc599e536b26d90309fb5ec04215ff22e032`.
Executable SHA-256
`feba5ab24e662a5667df3abbe05378f8b26b5a26bbd0109e2db193bfb2712a69`.
Go 1.25.2 and Lattigo v6.2.0 ran on Apple M1 Max macOS 27.2.1
ARM64. The command and environment are bound, including GOMAXPROCS=1,
GOGC=100 and GOMEMLIMIT=2200MiB. Public cases are fixed and key and
ciphertext samples use fresh entropy. One 5.689-second execution
completed after the acknowledged Prune hold, with five process
samples, a maximum 2.102-second gap and zero sampled competitors.
The UUID, actual Popen process, source, executable, command, interval,
timed records, result and process log are checked together. The observer
only describes the processes seen at each observation.
[Launch manifest](../../benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d/expected.json) ·
[Prune hold](../../benchmarks/batch-241-early-bgv-transaction/prune-hold.json)

```sh
bundle=benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d
python3.12 -B -m experiments.replay_b239_classifier_transaction "$bundle" --verify-summary
python3.12 -B -m experiments.replay_b240_bgv_early_drop --verify --require-admission
```

For a new native execution, prepare `observe_cpu_window` with
`--mode classifier-early-bgv` on the pinned source, then run that
mode using a fresh coordinated exclusive allocator reservation.
The prepared test is `TestBatch241ClassifierTransaction` in the
quantized Go module. The cited replay verifies the archived timing
and qualification bundles.
