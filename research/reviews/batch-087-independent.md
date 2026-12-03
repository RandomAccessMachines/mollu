# Batch 087 independent review

## Phase, scale and key geometry

The level-six FFN handoff has default metadata scale and decoded
values multiplied by 64. Both arms compensate with the same factor
`1/64` in the public W1/W3 mask. I checked every packed weight in the
pinned fixture against dividing W1 and W3 before forming the complex
coefficient. Both expressions produce equal binary64 values here.
Both preparations use the same decoded complex weights. Increasing
the plaintext encoder's scale from `Q6` to `4*Q6` leaves those weights
in the same units while the subsequent rescale changes the gate
scale from `2^34` to `2^36`. The encrypted evaluator passes that
gate directly to the activation. [Frozen ladder](../batches/087-antiderivative-scale-ladder.md) ·
[Go implementation](../../experiments/quantized/stories_activation_ladder_test.go)

From the blocked evaluator, the fourth-power branches end at
`G^4/(Q5²*Q4)` and `G^4/(Q5²*Q4*|a8|)`, where `G` is the actual
gate scale and `a8` is the leading coefficient in the odd factor
of the antiderivative. The final hidden scale is
`H=G^9/(Q5⁴*Q4²*Q3*Q2*|a8|)`. I recomputed it with exact rational
arithmetic using the binary64 coefficient from the public fit. The
ordinary real extraction multiplies by the Gaussian integer `−32i`
because the fixture has `ComplexStep=1/64`. With the down plaintext
scale `2^34*Q1/H`, one final rescale returns exactly `2^34` in the
scale model. The Go path verifies level zero, degree one, batching,
NTT order, ordinary tag and scale again after serialization and after
adding the real carried residual. [Blocked activation](../../experiments/quantized/stories_ffn_blocked_eight_test.go) ·
[Pinned coefficients](../../benchmarks/batch-074-first-layer-refit.json)

| One-P profile | Gate log scale | Hidden log scale | W2 plaintext log scale |
| --- | ---: | ---: | ---: |
| Control | 34 | 35.0356390372 | 32.9643444525 |
| Boosted | 36 | 37.0356197722 | 32.9643582139 |

I checked the five new primes and every closer available `1 mod
65536` candidate by trial division. They are nearest in fixed Q-index
order with distinctness enforced. Q3's closer prime is already used
by Q1. The five replacements add `10.0000330215` bits to `log₂(QP)`.
The cap union, limb counts and prepared buffer sizes remain equal.
Both arms derive their secret from one ternary coefficient draw and
issue separate keys and separate encryptions over the two Q lists.
This changes the published modulus and the realized arithmetic.
Concrete security matching and joint related-key security remain
open.

## Measurement scope

The weighted activation error is `T(h−F(g))`, where `g` and `h` are
the actual physical decodes of that arm's encrypted gate and
antiderivative. Its public map `T` uses the same W2 quotient, real
extraction and fold in both arms. It removes the effect of direct
gate displacement from the reference by evaluating `F` on that
gate, and measures the residual in final FFN units. The reference
uses binary64. Any additive real integration constant vanishes in
`T`. The inputs `g` and both realized key banks can differ across
profiles. The paired result measures the combined ladder under the
declared inputs and draw policy. Attribution to individual primes or
rounding steps requires a separate intervention.
[Physical slot reference audit](batch-085-independent.md)

## Qualification outcome

The archived process recorded 32 separate ciphertexts in 16 token
pairs under two fresh shared-secret draws. Both arms passed all 16
requests and all eight physical checkpoints. I reconstructed both
paired medians independently. They were `0.2486875123` and
`0.2486163866`, below the frozen one-half target. All sixteen ratios
fell between `0.236617` and `0.258532`. This is a roughly fourfold
sampled reduction in weighted antiderivative RMS.
[Raw qualification](../../benchmarks/batch-087-activation-ladder-qualification.json) ·
[Bound process](../../benchmarks/batch-087-activation-ladder-qual-process.json)

| Result over sampled requests | Control | Boosted |
| --- | ---: | ---: |
| Peak full-physical final complex error | 4.903913e−4 | 2.398514e−4 |
| Aggregate original-model relative error | 0.574084% | 0.574019% |
| Worst original-model relative error | 3.940483% | 3.940568% |
| Native serialized key bytes | 2,301,707,262 | 2,301,707,262 |
| Prepared coefficient bytes | 436,207,616 | 436,207,616 |
| Maximum exposed `log₂(QP)` | 749.412821498 | 759.412854519 |

Both arms send 10,486,382 bytes and return 524,606 bytes. The result
qualifies the tested one-P ladder as a precision improvement at the
same serialized and prepared footprint, with the explicitly larger
modulus. Key residency, deployment timings, security equivalence and
uniform CKKS precision remain open. The experiment establishes a
workload-specific scale-scheduling result.

I ran the source- and executable-checked replay on macOS ARM64 with
Python 3.12.10. It binds the recorded Go 1.25.2 execution, input
roster, source, bytes and all eight gates. I independently checked all
32 reported model denominator energies against the pinned fixture.
The negative replay accepts a finite control-only failure and
validates an explicitly failed candidate recording. Nine mutations
cover nonfinite errors, altered prime and scale, stale process hash,
reused ciphertext, incomplete inventory and incorrect paired median.
This review audited the recorded encrypted execution and did not
launch another campaign. [Acceptance replay](../../experiments/stories_activation_ladder_replay.py)

~~~sh
set -o pipefail
python3 -m experiments.stories_activation_ladder_replay --check-current-sources \
  | diff - benchmarks/batch-087-activation-ladder-replay.json
~~~
