# Independent review of Batches 101 and 102

Reviewed the specifications frozen at `1b6d2f2`, the three Lean
statements, the pinned tfhe-go implementation, the public fixture, and
the fresh paired raw receipt. The conditional variance result survives.
Adaptive rounding removed the observed ten-step address misses, and
the prospective lane gate still rejects all three modes.
[Frozen claims](../batches/101-categorical-lean-targets.md) ·
[Holdout protocol](../batches/102-categorical-cubic-holdout.md)

## Mathematics and implementation

For a fixed public mask, minimizing the sum of squared deviations
from the residual mean is equivalent to minimizing jointly over the
integer lifts and a real center. Fixing the center makes each lift a
nearest-integer choice. The minimum over centers exists by continuity
and periodicity. At a tie, a common upward choice preserves the fixed
center objective. Subtracting the virtual-zero lift produces precisely
one of the cuts tested in descending fractional-residue order. This
argument proves unrestricted integer-lift completeness. The archived
4,096 finite residue checks provide a separate regression against
bounded lift enumeration.

The executable uses the pinned block-four binary sampler. It makes one
uniform five-state choice in each of 205 blocks, and the large GLWE
secret appends 204 ordinary binary positions. The 820-coordinate short
secret is a prefix of the same allocation. Under the fixed-mask key
law the block variance calculation is valid. Once the body is taken
into account, its rounding residual can be correlated with the mask
residual. The exact counterexample with residues `(0,0,1,4)` and
state 4 still applies. Conditional variance of the centered mask term
does not determine an individual address error or a tail probability.
[Sampler](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/math/csprng/binary_sampler.go#L54-L68) ·
[Secret generation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor.go#L137-L150) ·
[Secret allocation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor_key.go#L29-L46)

The implementation uses the plus-sign phase. Each compensated mode
places the rounded mask coordinates on the coarse grid and rounds the
body after subtracting the total mean correction. The negative
remainder branch implements floor after adding the half-step. The
body numerator fits a signed word because `D = 2^53` and the 820
summands each have magnitude below `D`. Every emitted value is an
integer multiple of `D`, exactly representable in the pinned native
`ModSwitch` floating-point conversion. Its subsequent round preserves
the encoded address. All three modes exercise the same four tables
and the same blind-rotation bank within each key draw.
[Go harness](../../experiments/quantized/stories_categorical_cubic_test.go) ·
[Native address conversion](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go#L40-L62)

The carry diagnostic uses a low unsigned word and its signed high
extension. Each signed mask addition combines sign extension with the
unsigned carry-out. Interpreting a negative final low word as signed
adds one to the emitted high word. Thus the emitted values meet the
integer identity `body + selected signed masks = phase + carry*2^64`.
The harness compares the phase to trusted modular decryption. A
temporary Go test overlay compared the actual implementation against
`big.Int` on 4,096 four-coordinate cut fixtures, 112 full-dimension
packets per mode, and 1,284 signed-lift fixtures including endpoint
words. It checked exact residual scores and tie order, independent
floor division for the body, and native switching on aligned values.
All passed. The overlay adds no production code and the archived
literal replay commands below do not depend on it.

The three Lean declarations match their frozen interfaces. Direct
Lean 4.29.1 checking and `#print axioms` reported `propext` and
`Quot.sound` for the integer score identity, with `Classical.choice`
also reported for the two finite-sum real identities. Common-cut
completeness is a mathematical argument in the batch report. The
proofs do not model word arithmetic, tie order, the sampler, or the
empirical gate.
[Lean statements and proofs](../../Mollu/CategoricalRounding.lean)

## Independent holdout replay

I regenerated the fixture byte for byte from the archived checkpoint
and separately recomputed the table residuals, address displacements,
and learned feature errors from raw integer phases and exact rational
arithmetic on the archived public inputs. There are four fresh bank
fingerprints and 376 distinct paired input fingerprints. Each draw
uses the 72 model heads and 22 boundary probes. The order advances as
declared. The paired observations within one draw share one key bank.

| Mode | RMS address error | Address misses >10 | Lane cap exceedances | Peak feature error | Complete gate |
| --- | ---: | ---: | ---: | ---: | --- |
| Nearest | 3.920079 | 2 | 4 | `3.968066e-5` | Fail |
| Fixed mean | 3.490108 | 1 | 5 | `9.448971e-5` | Fail |
| Adaptive | 2.974180 | 0 | 1 | `7.405123e-5` | Fail |

The independent extraction found two nearest misses in draw 1,
`model:259:421:2` at +11 and `model:490:505:1` at −13. The raw receipt
and replay preserve both. Fixed mean misses the latter at −12.
For adaptive, the draw-1 lane-1 error on `model:59:218:5` is
`6218410557440` raw words against the fixed cap `5793910702080`.
The 7.33% overshoot triggers rejection even though all observed features
pass `5e-4`. Preserve this failure when assessing the priced return and
the larger-profile experiment.
[Raw data](../../benchmarks/batch-102-categorical-cubic-raw.json) ·
[Exact replay](../../benchmarks/batch-102-categorical-cubic-replay.json) ·
[Frozen lane caps](../../benchmarks/batch-099-cubic-joint-noise.json)

## Evidence and disposition

The checked replay rejected four deliberate mutations involving the
recorded source hash, fixture bytes, supplied binary, and within-packet
mode order. The receipt's source hashes describe the files read by the
runner. The executable hash matched the prepared local binary when
supplied explicitly. This binds the replay to the archived bytes. It
does not provide the launch-bound provenance or CPU reservation of a
confirmatory timing run. Reconstructing the checkpoint-derived
numeric fixture requires the separate fixture reproduction below.
The raw receipt contains phase and carry diagnostics but omits masks.
The paired conditional-variance sums for the actual random masks
were not recorded. The analytic ordering and B101 simulation remain
the variance evidence, while B102 contributes the address and output
observations. No encrypted campaign was rerun for this review.

The adaptive cut changes public preprocessing with no change in the
four rotations per head or the blind-rotation key geometry. The local
rounding medians of 0.833, 5.792 and 9.416 microseconds are diagnostic.
The key bank already encrypts coordinates of its own GLWE secret
prefix and the deployment would add bridge material. The tested
sampled correctness gives no joint-key security result. The nearest
known mathematical ideas remain circular squared-distance means and
TFHE mean adjustment. The surviving claim is a categorical rounding
rule with a conditional variance guarantee and improved sampled
addresses. The full component misses its predeclared acceptance
contract. [B101 prior-art analysis](../batches/101-categorical-rounding.md)

Replayed locally on Darwin arm64 with Python 3.12.10, NumPy 2.3.2,
Go 1.25.2, and the pinned Lean toolchain. The binary check below uses
the retained test executable from the measured run.

```sh
python3 -m experiments.stories_categorical_rounding \
  --verify benchmarks/batch-101-categorical-rounding.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_categorical_cubic fixture \
  ../prune-fhe/build/session-v2/assets/stories260K.bin \
  | diff - benchmarks/batch-102-categorical-cubic-fixture.json
python3 -m experiments.stories_categorical_cubic replay \
  --binary .check/b102/quantized.test \
  | diff - benchmarks/batch-102-categorical-cubic-replay.json
```
