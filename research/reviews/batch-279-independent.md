# Batch 279 · Independent reduced-energy review

Both layouts failed the coefficient chart in the one frozen
paired draw. The retained residual and strict ScaleDown
passed. The independent replay used source revision
`9f617e461afd23f065bb425336d4c8c71c98118d` and the raw SHA-256
`b9d4f514d2216a193a0b1e7ccbbf6781c4e880a317574c1214eec9050a2d7087`.
[Frozen protocol](../batches/279-reduced-energy-spec.md)
· [Raw receipt](../../benchmarks/batch-279-reduced-energy-raw.json)

## Scale and representative checks

The paid multiplication uses `k=23034` on the Q2 residual.
The pinned ordinary rescale divides by the discarded prime
using its centered representative. In coefficient coordinates
this subtracts the centered Q2 residue before exact modular
division in each retained limb. The native source checked the
modular multiplication before rescale. The archived scale
and coefficient arrays verify the resulting public relations.
The receipt contains insufficient component data to replay
the individual Q2 rescale quotients independently.
[Pinned rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go#L101-L121)

The effective squared-input scale is `D=2^51·k/q2`, about
47,173,619.347, after the original factor-two C retag. The chart
scale is `S=7·D²·2^19/q1`, about 906,727.075. At Q0, retagging
the clone to `2^20` gives `q0/(8·2^20)=1.976562619…` and the
stock nearest-integer multiplier 2. This branch stays at level
zero and returns scale `2^21` with error-scale ratio `2^24/q0`.
The normalized phase coefficient is `center(2n,q0)/q0` for
charted coefficient `n`. Its new ideal amplitude `2S/q0` is
approximately `0.109371987`. Reusing the B272 amplitude
without correction would shrink the ideal argument by about
`2.75e-5` fractionally, contributing up to `2.728e-4` absolute
inverse error on the original real domain.
[Pinned ScaleDown](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L566-L613)

An ideal control rounded the thirty-two B219 prepared chart
coefficients once to scale `S`. Its maximum prepared errors
were below `5.43e-7` for B and `6.84e-7` for the paired C norm.
The model errors, including the original prepared-to-model
difference, stayed below `1.89e-4`. The strict radius was
`0.08579021434`. This control separates last-digit resolution
from the native arithmetic that produced the observed chart.

## First failing region

The independent check summed the 64 signed negacyclic
automorphisms directly on the saved pre-fold phases. For
stride `s`, term `j` sends `X^i` to `X^(i·5^(sj))` modulo
`X^8192+1`, then the sum is centered modulo Q0. This matches
the ideal semantics of the six composed native rotations
and additions. It preserves the actual pre-fold state.

| Measured or replayed quantity | B | C |
|---|---:|---:|
| Retained residual model error | `3.12410e-4` | `3.17446e-4` |
| Ideal fold prepared chart error | `3.72739e-3` | `4.44619e-3` |
| Ideal fold off-support error | `3.95268e-3` | `6.46280e-4` |
| Native prepared chart error | `4.06558e-3` | `5.11454e-3` |
| Native fold residual, peak coefficient counts | 2,323 | 1,768 |
| Strict phase radius | `0.08562388` | `0.08564595` |

Both chart and off-support errors already fail after an ideal
fold of the recorded pre-fold phase. Removing the fold's
measured error alone cannot rescue this draw. This comparison
leaves the separate effects of earlier key switching, diagonal
encoding and the Q1 rescale unresolved.

The paired C square reference is (u^2+i v^2) for (z=u+iv).
Its monomial (M=X^{N/4}) satisfies (M^2=i) in the decoded
slots. Applying the two scale retags to the plus and minus
branches gives (((z+w)^2-i(z-w)^2)/4) for conjugate readout
`w`. With (w=\overline z+\eta), the input perturbation adds
((u-v)\eta+(1-i)\eta^2/4) before output relinearization.
This explains why a conjugation error at the reduced input
scale can affect C differently. The recorded `1.26e-3` square
diagnostic lacks separate conjugate values for attribution.
[Native source](../../experiments/quantized/stories_b279_reduced_energy_test.go)

The shared bank replay gives 7,736,576 seeded serialized bytes
and 15,466,496 expanded coefficient bytes. Each arm's observed
request and reply lengths total 2,361,698 bytes. The trial used
the reduced Q basis throughout the N8192 producer. It issued
no keys for a basis transfer, a higher ring, or refresh. It
supports a scoped rejection of this parameter choice. No
encrypted rerun or timing was performed for the review.

```sh
set -o pipefail
python3.12 -B -m experiments.replay_b279_reduced_energy \
  | diff -u benchmarks/batch-279-reduced-energy-replay.json -
```
