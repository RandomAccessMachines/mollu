# Batches 099–100 independent review

## Conditional joint bound

Write the signed coarse address as `r=8j+s` with `0≤s<8`.
If `r₀=floor(32g)` and `c=(2j+1)/8`, then
`32(g−c)=(r₀−r)+frac(32g)+s−4`. The last two terms
together with the constant lie in `[−4,4)`. The ten-step
condition therefore implies `|g−c|≤7/16`. At this radius
the largest absolute nodal product is `585/65536), and
the compensated rounding factor is `7015/2^30`. The
nearest clipped center is at magnitude `97/8`, so the
tail calculation starts at `187/16`. Independent exact
arithmetic gives a clear feature bound of `1.823086274e-4`.
[Frozen displacement and noise contract](../batches/099-cubic-joint-noise.md)

I checked the dyadic gap word digest after recreating all
262,144 token pairs from the pinned checkpoint. I treated
the computed binary64 head projections as dyadic numbers
and independently scanned every pair and all 64 features.
The check used nonnegative Horner evaluation of the four
lane bounds, one upward rounding on the absolute signed
head weight difference, upward rounding on its product,
and successive upward sums over eight heads. The
coefficient terms were formed from exact integer phase
residuals and power-of-two decoding scales. The upper
dyadic values reproduced the archived results. For each
physical profile the maximizing witness was `(259,421,20)`.
I also evaluated the chosen witness directly over rational
differences of stored floating-point projections.
[Joint receipt](../../benchmarks/batch-099-cubic-joint-noise.json)

| Profile | Projected residual upper bound | Clear plus residual bound |
| --- | ---: | ---: |
| Degree 1,024 and two digits | 2.191734238e−4 | 4.014820512e−4 |
| Degree 1,024 and three digits | 2.951237548e−5 | 2.118210029e−4 |
| Degree 4,096 and two digits | 9.085266647e−4 | 1.090835292e−3 |
| Degree 4,096 and three digits | 1.330681844e−4 | 3.153768118e−4 |
| Degree 1,024 and two, prospective fixed caps | 2.739667834e−4 | 4.562754108e−4 |

The joint sum allows arbitrarily correlated errors within its
supplied lane caps. It preserves dependency between each gap
and its actual public feature weight. The quarter-turn guard
and an error strictly below a quarter turn keep the real
signed decode on the intended branch. The caps come from
observed arithmetic and are premises for any future encrypted
application. The all-pair bound is over the fixed dyadic gap
words and the realized binary64 projection. Upward rounding
of that sum and verification of one maximizing witness serve
different purposes. The former requires the complete finite
scan, and the latter is replayable without the checkpoint.

## Fresh-mask replication

The new raw receipt uses the same executable digest, Go-source
digests, fixture hash and runtime settings as Batch 097. I
verified the actual executable at the recorded hash. The
runner creates fresh encryptors for each draw, uses the small
key prefix in both layouts, and generates each evaluation
bank on demand. All four arms within one draw have identical
packet digests, recorded input noise and coarse addresses.
The two-draw run has 108 distinct packet digests and eight
distinct bank digests, all disjoint from Batch 097. The public
probe labels, gaps, and reference values are the same fixture.
[Pinned runner](../../experiments/quantized/stories_interleaved_cubic_test.go) · [Frozen replication](../batches/100-cubic-fresh-masks.md)

I re-evaluated each selected cubic using signed phase words
in exact Horner arithmetic. All intended decoded phases
and their residuals used their centered representatives.
The degree-1,024 two-digit arm gives the following actual
maximum feature errors across the four model pairs in each
draw. It has a raw bank geometry of 51.25 MiB.

| Draw | Maximum coarse displacement | Maximum sampled feature error |
| --- | ---: | ---: |
| 0 | 8 | 3.16148e−5 |
| 1 | 12 | 7.26802e−5 |

Pooled fresh lane maxima in integer torus words are
`[6118454329344,4373418213376,5136522805248,7155017842688]`.
The independent all-pair outward scan gives a joint ceiling
of `18240828/2^36`, about `2.654390e-4`. Conditional on
the declared address event, this would leave `5.225239e-5`
of the feature budget before either conversion or any
retained-gap arithmetic error.

The replication stops under its frozen ten-step rule. The
second draw's shared address for `model:478:375:4` moves
from −10 to 2. Its actual gap is `−318673931783/2^40` and
the selected bin is centered at `1/8`. The exact center
distance is about `0.414832253`, within `7/16`, and the
observed feature accuracy is below the final gate. This
isolates a failure of the prospective address rule on that
sample. Both gadget depths on the same mask share the miss.

The 108 packets use fresh masks and keys on the repeated
public roster. The separate four-draw protocol proposed in
Batch 099 calls for unseen public pairs and fixed lane caps.
The replication leaves that protocol, uniform address and
noise probabilities, matched security, and the charged
encrypted return open.

## Reproduction

I matched the fresh raw SHA256
`1db09e398033ae2404bc5de4d4c5533ec4e2fb0b38fce5575557babe11ea1fdc`
on macOS ARM64. Both independent all-pair scans used Python
3.12.10 and NumPy 2.3.5 with one BLAS worker. The following
reproduces the witness and the committed Batch 099 scan.

```sh
python3 -m experiments.stories_cubic_joint_noise \
  --verify benchmarks/batch-099-cubic-joint-noise.json

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_cubic_joint_noise \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --verify benchmarks/batch-099-cubic-joint-noise.json
```
