# Batches 040–041 exact inference on a trained classifier

The frozen quadratic classifier correctly classifies 1,670 of 1,797
held-out images (92.93%). The fitted floating-point model classifies
1,671 correctly. An exact cyclic dynamic program bounds the deployed
integer scores over the full pixel cube. Per-output midpoints reduce
the radius from the termwise 25,914 to 25,456. Exact extrema improve
it further to 21,267. All three bounds lead to batching prime 65,537
at degrees 4,096 and 8,192. The replay checks 64 small exhaustive
comparisons, the 20 full-width extremal witnesses, and the stored
held-out fixtures. A rational normal-equation residual bounds the
coefficient rounding. The archive hash and fit versions are recorded
with the model. [Dataset](https://doi.org/10.24432/C50P49) ·
[Frozen classifier](../batches/040-centered-integer-classifier.md) ·
[Model and exact replay receipt](../../benchmarks/batch-040-centered-digits-model.json)

## Matched partition of the encrypted graph

One encrypted input supplies five score ciphertexts with two scores
each. BGV uses both CRT rows. CKKS uses the real and imaginary
coordinates after its real-valued neighbor square. Each path uses
31 rotations across six Galois keys, one relinearization, ten weighted
plaintext products and five bias adds. The original Q50+38/P45
shape failed both score gates. The first BGV diagnostic retained
exact inputs, neighbor squares and weighted terms for class pair zero
but failed after the sum and bias. The zero-mask cases passed. The
balanced Q44+44/P45 shape passes both paths on all 32 held-out and 20
extremal images with unused lanes filled by deterministic repetition.
Exact Q is `[17592186028033,17592186175489]` and P is
`[35184372121601]`. CKKS carries terminal scale `2^84` and finishes
at level 1 without rescaling. With the same level and input, BGV
outputs exact scores. The CKKS gate is 0.25 raw score units per
real or imaginary coordinate. [Original failures](../../benchmarks/batch-040-original-profiles.txt) ·
[Passing encrypted checks](../../benchmarks/batch-040-balanced-correctness.txt)

| Queries | BGV median online | CKKS median online | Paired BGV / CKKS | Paired range |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 38.605 ms | 38.667 ms | 0.99636 | 0.97178–1.00796 |
| 32 | 38.767 ms | 38.576 ms | 1.00574 | 0.99650–1.03137 |

These are diagnostic serial macOS ARM64 timings with two fresh
key blocks per scheme and width, AB/BA order, two extremal warmups
and four held-out observations per block. The 32-query timing repeats
the same public batch within each key block. Online time spans from
the neighbor rotation through the last score. Encoding, encryption,
decryption, decoding and serialization sit outside that span. The
decode span measures centered arrays. Threshold rounding and adding
the fixed offsets are outside it. The maximum timed CKKS discrepancies
were 0.04312 and 0.07298 raw score units at widths 16 and 32. Both paths
encoded 5,506,630 key bytes, 262,478 input bytes and 1,312,390 output
bytes. The graph, physical formats and sampling parameters are matched
for this engineering comparison. Security and process residency remain
unmeasured. There is no consistent online gain or wire saving on this
packing. [Raw observations](../../benchmarks/batch-040-balanced-m1-max.json)

## Joint recovery at the smaller plaintext prime

Keeping scores 0–8 and replacing score 9 with the sum gives an
integer determinant-one change of coordinates. The replacement score
has exact range [−1,905, 8,769]. The widest retained interval spans
40,146. At degree 4,096 these fit modulo 40,961 and preserve the
original ten released integers. Score 9 alone takes −20,139 and
20,822 at the two recorded witnesses. Its residue alone cannot
distinguish them. This witness leaves recovery with all the existing
residues or other client information open. The before-rounding
classifier has a constant total because its one-hot labels add to
one. The bound uses the actual rounded coefficients.
[Frozen statements](../batches/041-joint-score-recovery.md) ·
[Exact witness and range replay](../../benchmarks/batch-041-joint-digits-basis.json)

| Nominal Q/P shape at N=4,096 | Ordinary BGV at T=65,537 / 40,961 | Scale-invariant at T=65,537 / 40,961 |
| --- | --- | --- |
| 58 / 50 | fail / fail | fail / fail |
| 54 / 54 | fail / fail | fail / fail |
| 36+37 / 35 | fail / fail | fail / fail |
| 44+44 / 45 | pass / pass | pass / pass |

The two low-budget follow-ups replayed the encrypted input and
neighbor square exactly before their first score failure. The exact
failure mechanism after the square remains open. The wider control
checks 56 test and extremal fixture records (55 distinct pixel vectors)
and reconstructs all ten original scores. Both successful bases use 2,754,118 key bytes,
131,406 input bytes and 657,030 output bytes. Changing the plaintext
prime succeeds at wider Q with the same operations and wire shape.
None of the three screened low-budget profiles is suitable for this
graph. The correctness diagnostic records `correct` per arm because
the expected failures also exit the Go harness successfully. The
wide controls are separate key draws and provide no timing ranking.
[Q58 receipt](../../benchmarks/batch-041-single-58-50.json) ·
[Balanced one-limb receipt](../../benchmarks/batch-041-single-balanced.json) ·
[Two-limb receipt](../../benchmarks/batch-041-two-limb.json) ·
[Wider exact control](../../benchmarks/batch-041-wide-control.json)

Lean proves interval lifting from a congruent residue and recovery
of the omitted score when the other scores are exact. Prime selection,
range analysis and the rounded model are exact executable results.
The encrypted path is sampled correspondence. Uniform noise,
concrete security, joint evaluation-key security and a backend
refinement remain open. [Theorems](../../Mollu/ScoreBasis.lean) ·
[Independent review](../reviews/batches-040-041.md)

Use client-prepared class stripes in both schemes to make the next
comparison stronger. At 16 and 32 queries the existing physical
rows fit four and two distinct class pairs, respectively. Use a
masked or otherwise verified within-stripe score reduction with
the same release contract. Derive the output and rotation counts
from the actual packing before testing any new ciphertext shape.
Hold one-limb adoption until a changed computation justifies a new
correctness screen.

## Reproduction

~~~sh
python3 -m experiments.centered_digits --verify benchmarks/batch-040-centered-digits-model.json
python3 -m experiments.joint_score_basis | diff - benchmarks/batch-041-joint-digits-basis.json
mkdir -p .check/replay-b040-b041
(cd experiments/quantized &&
 GOGC=100 GOMAXPROCS=1 MOLLU_CENTERED_040_RECEIPT="$PWD/../../.check/replay-b040-b041/paired.json" \
 go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch040CenteredDigitsTiming$')
(cd experiments/quantized &&
 for profile in single-58-50 single-balanced two-limb wide-control; do
   GOGC=100 GOMAXPROCS=1 MOLLU_DIGITS_041_PROFILE="$profile" \
   MOLLU_DIGITS_041_PILOT="$PWD/../../.check/replay-b040-b041/$profile.json" \
   go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch041JointDigitsOneLimb$' || exit
 done)
~~~
