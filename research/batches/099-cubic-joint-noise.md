# Batch 099 projected noise on the unchanged cubic lookup

Frozen 2026-12-03 KST at `1dfb36a` after the archived Batch
097 runs and a preliminary local projection check. Use the
same cubic table, full-mask input, four outputs, fixed-point
retained gaps and `5e-4` final gate. This batch introduces a
different sufficient address and noise condition. It charges no
new ciphertext executions and leaves the original outcomes in
Batches 097 and 098 in place.
[Encrypted component](097-interleaved-cubic-lookup.md) ·
[Derivative enclosure](098-cubic-address-envelope.md)

## Frozen test

Let `g` be the retained dyadic gap, `r₀=floor(32g)`, and `r`
the signed realized coarse exponent. Require `|r−r₀|≤10`.
Write `r=8j+s` with `0≤s<8` and `c=(2j+1)/8`. Since
`32(g−c)=r₀−r+frac(32g)+s−4`, this implies `|g−c|≤7/16`.
Check the newly reachable bin −78 as the signed alias of bin 50.
Use the Batch 098 exact fourth-derivative upper bound, the
sign-aware interpolation product on the radius `7/16`,
compensated coefficient rounding on that interval, the clipped
tail bound, and Batch 098's outward gap perturbation and head
sensitivity envelopes. The error is conditional on these clear
data bounds and the address event.

For each layout and gadget depth, use the largest absolute
phase residual in each output lane over both archived draws.
Keep these four bounds separate. Verify no archived phase wrap
changes the decoded difference. If each future lane has centered
torus phase error at most its supplied bound `E_k`, the frozen
quarter-turn guard and bounds below a quarter turn preserve
signed decoding. At a retained gap `g`, its cubic error is
bounded by `Σ_k E_k γ_k |g|^k`, where `γ_k` is the
exact torus-to-decoded-coefficient gain. A condition for the
whole output is

```text
clear_feature_bound +
max_{u,v,i} Σ_h |U_{h,u,i}−U_{h,v,i}|
                  Σ_k E_k γ_k |g_{h,u,v}|^k
≤ 5e-4.
```

Here `U` is the pinned binary64 output projection of the
value, interpreted as dyadic entries, and the exact `g`
words use the archived fixed-point model. Scan all 262,144
ordered pairs and 64 features, propagating upward binary64
rounding in every nonnegative product and sum. Enclose signed
weight differences before taking their magnitudes. Round the
final maximum upward to a dyadic grid of step `2^-36`.
Store an exact dyadic witness for the selected maximum, plus
source and archive digests. A cheap archival check verifies
the witness and algebraic budget. The complete scan checks the
all-pair upper bound and uses the pinned checkpoint.

Also test a future fixed lane budget equal to `5/4` times
each pooled archived maximum at degree 1,024 and two digits,
rounded up to integer torus words. The margin and lane limits
are fixed before new encryption. A future gate uses four
independent key draws at the same profile, the maximizing pair
`(259,421)`, eight distinct additional pairs sampled with
PCG64 seed `0xB099` outside the Batch 094 model roster, and all
22 synthetic boundary probes. Stop advancement if any address
escapes the ten-step window, any phase residual exceeds its
fixed lane budget, or any observed whole feature exceeds the
declared gate. Passing advances only to a charged return test
under the stated observed conditions. The finite cohort
supplies no cryptographic tail probability or return guarantee.

## Result

The exact clear bound at radius `7/16` is `1.823086274e-4`,
leaving `3.176913726e-4` beneath the feature gate. Both archived
draws had maximum exponent displacement ten. The largest
projection of a common unit torus error in the four lanes is at
most `741.350756134`. The joint maximum occurs at tokens
`(259,421)` and feature 20. This bound keeps large logit
magnitudes paired with their actual feature weights across the
full finite checkpoint.

| Degree and digits | Joint projected bound | Combined clear and residual bound |
| --- | ---: | ---: |
| 1,024 and two | `2.191734239e-4` | `4.014820513e-4` |
| 1,024 and three | `2.951237548e-5` | `2.118210029e-4` |
| 4,096 and two | `9.085266647e-4` | `1.090835292e-3` |
| 4,096 and three | `1.330681844e-4` | `3.153768118e-4` |
| 1,024 and two, future lane caps | `2.739667835e-4` | `4.562754109e-4` |

The future lane caps in integer torus words are
`[7657116497920, 5793910702080, 5668560051200, 7178368286720]`.
They leave approximately `4.37e-5` of the original `5e-4`
budget before any other approximation or arithmetic error.
The two-digit small-ring profile now meets the narrower
conditional calculation. The lane caps extrapolate sampled
maxima and the address event engages no tail guarantee.
The original one-bin failure remains true under its original
window. No fresh encrypted sample was collected in this batch.
[Exhaustive screen and exact witness](../../benchmarks/batch-099-cubic-joint-noise.json) ·
[Prior encrypted evidence](../reviews/batch-097-independent.md)

## Reproduction

The first command checks hashes, the exact address and lane
envelopes from the archived runs, and every rational maximizing
witness and budget. The second recomputes the full scan using
the pinned model and binary64 weighted projection implementation.
The archived scan used macOS ARM64, Python 3.12.10 and NumPy
2.3.5 with one BLAS worker.

```sh
python3 -m experiments.stories_cubic_joint_noise \
  --verify benchmarks/batch-099-cubic-joint-noise.json

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_cubic_joint_noise \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --verify benchmarks/batch-099-cubic-joint-noise.json
```
