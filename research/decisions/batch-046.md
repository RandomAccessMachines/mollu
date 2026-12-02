# Batch 046 two encrypted nonlinear stages on a trained model

The exact BGV joint basis completes the trained two-stage classifier
in **15.30 ms per eight-query batch** on the diagnostic CPU host.
The passing split-rotation CI-CKKS control takes 18.01 ms. The
paired median complete-time ratio is 0.845. BGV uses **39.1% less
serialized evaluation-key material**, and both transfer 524,956
serialized ciphertext bytes per batch. The exact benefit is scoped
to these accepted sampled profiles. Testing BGV at the CI profile's
exact Q and P fails the final gate. [Paired comparison](../../benchmarks/batch-046-joint-ci-ckks-206-split-rotation-m1max.json) ·
[Common-modulus screen](../../benchmarks/batch-046-matched-moduli-screen-m1max.json) ·
[Replay of all paired receipts](../../benchmarks/batch-046-comparison.json)

## Real trained graph

The four-symbol quantizer and integer weights were frozen from
training and calibration. On 1,797 held-out images the new model
classifies 1,612 correctly, versus 1,606 for its refit linear
second-head control. The first-head-only control scores 1,584.
The older Batch 040 model scores 1,670 with a different graph and
quantizer. Both arms of Batch 046 evaluate the exact same new
two-stage model. It has 55 and 59 nonzero coefficients in the two
quadratic branches. A mixed fourth finite difference is −8, which
certifies a genuinely quartic dependence on these encoded pixels.
[Training protocol](../batches/046-learned-two-stage.md) ·
[Frozen model and fixtures](../../benchmarks/batch-046-learned-two-stage-model.json)

Server evaluation squares encrypted anchored input words, accumulates
the per-feature weighted phases and produces ten clean hidden scores.
It then squares those encrypted values, applies the learned second
head and releases ten rounded integers. Both designs use two
relinearizations at the merged layers. The feature-set alternatives
use one, two or four input ciphertexts, trading input work for fewer
first-stage rotations. Both execute a real layout, either two
independent BGV rows or the conjugate-invariant CKKS row. The requester
quantizes pixels and applies a public linear input transform. Neither
nonlinear stage uses client-side computation or interaction.
[Frozen encrypted comparison](../batches/046-encrypted-two-stage-protocol.md)

## Choose viable modulus and packing profiles

The original plaintext basis fits T=188,417, which supplies
4,096 BGV slots at ring degree 8,192. That capacity excludes
one-input BGV at width eight. The joint output replaces the last
transmitted score by the score sum, with the original score restored
exactly from that sum and the first nine. Exact affine relaxations
over the anchored pixel domain bound the lifted words by 71,877.
This permits T=147,457 and all 8,192 BGV slots at the same degree,
without changing the released model. The output radius in the original
basis is bounded by 87,599. [Joint output certificate](../../benchmarks/batch-046-joint-output-basis.json)

Depth is the limiting cost. The tested two-prime profiles at degree
4,096 fail the hidden gate. Several two-prime profiles at degree
8,192 get all 44 hidden records exactly, then fail every final
record. The two-prime joint attempts also fail all 44 finals.
Using actual BGV drops lowers the level of the rotations and the
returned ciphertext. Ordinary joint BGV at the 211-bit QP profile
passes both stages with three input primes and one returned prime.
At the CI control's exact 206-bit QP it recovers every hidden value
and fails all 44 finals. This is a concrete negative result for the
matched-modulus intervention. Smaller T restores occupancy and the
observed depth still requires three input primes.
[Initial screen](../../benchmarks/batch-046-first-screen-m1max.json) ·
[Modulus-drop screen](../../benchmarks/batch-046-rescale-screen-m1max.json) ·
[Joint narrow screen](../../benchmarks/batch-046-joint-screen-m1max.json) ·
[Joint survivor screen](../../benchmarks/batch-046-followup-screen-m1max.json)

CI-CKKS uses one real row, both native drops and the actual remaining
levels of each rotation key. Ordinary CI at 213-bit QP passes all
width-one blocks but fails width-eight hidden-extrema warmups under
the 0.25 raw-score gate. Its width-eight timed cases alone pass.
The targeted split of the first two feature rotations also fails
five of the twelve warmup gates across width-eight layouts. The
stronger fully split CI-206 uses radix-`2^32` gadget digits only on
first-stage feature rotations and satisfies every recorded gate.
Its lower QP is an accuracy and key-size tradeoff. The adjacent
214-bit ordinary headroom profile fails the width-one extrema
screen and is excluded. All failures remain in the raw receipts.
[CI profile review](../reviews/batch-046-ci-profile-screen.md) ·
[Selected screens](../../benchmarks/batch-046-selected-screen-m1max.json) ·
[Partial split comparison](../../benchmarks/batch-046-joint-ci-ckks-213-two-split-m1max.json)

## Measured costs and limits

| Passing paired configuration | BGV / CI median online | BGV / CI median complete | Paired complete ratio | BGV / CI key-bank bytes | Ciphertext bytes per arm |
| --- | ---: | ---: | ---: | ---: | ---: |
| Width 1, ordinary, one input per arm | 13.97 / 14.84 ms | 15.21 / 16.33 ms | 0.926 | 7,342,262 / 7,342,262 | 524,956 |
| Width 8, joint vs split, one input per arm | 13.94 / 16.45 ms | 15.30 / 18.01 ms | 0.845 | 7,342,262 / 12,061,910 | 524,956 |
| Width 8, joint vs split, two inputs per arm | 13.09 / 15.32 ms | 15.57 / 18.01 ms | 0.868 | 6,555,598 / 10,488,638 | 918,522 |
| Width 8, joint vs split, four inputs per arm | 12.38 / 14.40 ms | 17.13 / 19.28 ms | 0.891 | 5,768,934 / 8,915,366 | 1,705,654 |
| Width 8, joint vs split, one input per arm, fresh holdout | 14.06 / 16.55 ms | 15.39 / 18.26 ms | 0.851 | 7,342,262 / 12,061,910 | 524,956 |

Every block median favors joint BGV for the one-input width-eight
comparison. Its paired complete ratios span 0.825 to 0.870. The
same one-input width-eight profile is the best complete-time choice
within the observed BGV and CI settings. Four splits reduce the
online work and key bank but increase complete time and ciphertext
traffic. The scale-invariant BGV alternative uses a smaller bank
and loses latency to split CI over every comparable passing geometry.
The one-input width-one speed gain is paired with the same footprint.
[Ordinary measured control](../../benchmarks/batch-046-matched-bank-m1max.json) ·
[Scale-invariant comparison](../../benchmarks/batch-046-alternate-m1max.json)

A repeat on test indices 64–95 fixed the profiles and geometry
before inspection and used four fresh key blocks. Both arms met
every warmup and timed gate. The paired median across the 16
observations was 0.8509, with block medians 0.834–0.860. The
median of the four block medians was 0.8499. The maximum absolute
CI output error was 0.0216 in the timed cases and 0.1665 including
the extrema warmups. The exact arm released every score exactly.
[Holdout fixture](../../benchmarks/batch-046-fresh-holdout.json) ·
[Fresh raw timing](../../benchmarks/batch-046-fresh-holdout-m1max.json)

Timings follow the frozen ABBA schedule on an Apple M1 Max with Go
1.25.2, `GOMAXPROCS=1`, `GOGC=100`, four independent key blocks and
16 timed eight-query batches per arm. Complete time includes
quantization, packing, encryption, both encrypted stages, final
decryption and rounded release. Setup and the hidden diagnostic
decode are outside that interval. Setup medians are 23.66 and
26.63 ms for the one-input joint comparison. The timed sample-loop
process CPU medians are 15.73 and 21.24 ms per batch, with median
heap churn 6,694,720 and 8,693,948 bytes. That loop includes untimed
checks and serialization. Stored key and wire sizes count actual
objects. Peak resident memory and network time remain open.

The two winning arms have the same base coefficient degree but
different exact modulus bases, total log QP near 211 and 206, and
different ring structures. Both QP values lie below the ordinary
degree-8,192 modulus screening category. The ordinary-table check
does not establish equal security for standard and real-ring
transcripts. Both publish related-secret relinearization and
rotation keys. Joint KDM security, a uniform noise guarantee and
eligible isolated timing remain open.
[Independent review](../reviews/batch-046-two-stage-independent.md) ·
[Local kernel and executable verification](../reviews/batches-045-046-verification.md)

The prepared joint profile is a credible scoped cheaper-and-faster
candidate on one trained two-stage model at eight queries. It
leaves warm ciphertext transfer unchanged. The failed same-modulus
screen and the ordinary width-one result keep the overall research
objective open. The next discriminator is a high-occupancy feature
column pipeline using true scalar public weights in both schemes.
Scalar weights can avoid the dense plaintext encoding errors which
limited exact modulus reduction here. Give both schemes that control
and measure actual footprints before interpreting the new schedule.

## Replay

```sh
python3 -m experiments.two_stage_digits
python3 -m experiments.two_stage_joint_basis
python3 -m experiments.two_stage_holdout
python3 -m experiments.two_stage_compare \
  benchmarks/batch-046-matched-bank-m1max.json \
  benchmarks/batch-046-alternate-m1max.json \
  benchmarks/batch-046-joint-ci-ckks-206-split-rotation-m1max.json \
  benchmarks/batch-046-joint-ci-ckks-213-two-split-m1max.json \
  benchmarks/batch-046-fresh-holdout-m1max.json \
  | diff - benchmarks/batch-046-comparison.json
mkdir -p .check/replay-b046
(cd experiments/quantized &&
  GOMAXPROCS=1 GOGC=100 MOLLU_TWO_STAGE_046_ONLY=bgv-206-joint-matched-moduli \
   MOLLU_TWO_STAGE_046_SCREEN="$PWD/../../.check/replay-b046/matched-moduli.json" \
   go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch046TwoStageScreen$' &&
  GOMAXPROCS=1 GOGC=100 MOLLU_TWO_STAGE_046_ONLY_QUERIES=8 \
   MOLLU_TWO_STAGE_046_COMPARE=bgv-211-joint-standard,ci-ckks-206-split-rotation \
   MOLLU_TWO_STAGE_046_TIMING="$PWD/../../.check/replay-b046/joint-timing.json" \
   go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch046TwoStageTiming$')
```

To run the fresh cohort, use a new timing receipt path and set
`MOLLU_TWO_STAGE_046_FRESH_HOLDOUT=1` and `MOLLU_TWO_STAGE_046_ONLY_PARTS=1`.
