# Batch 087 matched whole-layer antiderivative scale ladder

Frozen on 2026-12-03 KST at `72e7636`, before compiling or observing
the boosted schedule. Batch 085 assigns the largest physical-slot
FFN term to the blocked antiderivative in eight of eight diagnostics.
Keep the sequential whole encrypted first layer, the public fixed
fits, ordinary 64-diagonal quotient W2, both residuals, `N=32768`,
one P prime and the final scale `2^34` at level zero. Compare the
frozen one-P profile with a modified one-P profile that boosts the
level-five gate scale to `2^36`. At Q levels one through five use
`68718428161, 68720459777, 68720066561, 68722032641, 68725309441`.
Choose the nearest unused NTT prime to four times each control
prime in increasing Q-index order. Raise the gate's prepared plaintext scale to four
times Q6. Keep its encoded mathematical weights and the exact
antiderivative polynomial fixed. Prepare W2 at the corresponding
scale `2^34 * Q1 / hiddenScale`. Both consume the same levels.
[Attribution](085-full-layer-error-attribution.md) · [Prior qualification](082-matched-first-layer-special-basis.md)

Write `g` for the gate scale and `c8` for the nonzero leading
coefficient of its even blocked factor. The exact scale model is
`hiddenScale = g^9 / (Q5^4 Q4^2 Q3 Q2 |c8|)`. The covariance of
this formula under a common factor on `g` and the four consumed
primes leaves a single factor on the hidden scale. Multiplying Q1
by approximately the same factor keeps the prepared W2 plaintext
scale near its baseline. The actual primes and polynomial
coefficient are used in the evaluator. The ideal scaling relation
does not predict the sizes of realized rounding errors.

Use the sixteen paired qualification requests of Batch 082, with
independent key draws and alternating arm order. For each pair lift
one realized ternary secret into the two Q bases and independently
encrypt the same fixed clear embedding. Preserve the existing
eight checkpoint and model gates. For each request compare the
decoded level-one antiderivative on the decoded actual gate with
the frozen clear antiderivative evaluated on that same gate. Apply
the actual quotient W2 slot addresses to both vectors to compute
the signed activation error in final FFN units. Record its RMS and
maximum across all 16,384 physical slots.

The proposed profile passes this qualification only when every
candidate sample meets the fixed `5e-4` physical gate, level-zero
ordinary scale/metadata and `5%` aggregate plus `15%` worst original
model gates. Require the median paired antiderivative RMS ratio to
be at most one half in each of the two key draws. Passing a candidate
does not require that the old profile pass every sample. A failed
candidate closes this particular ladder. Both share serialized limb
geometry. Report actual bytes and the additional roughly ten bits
of QP exposure separately. Use a qualification window with trusted
per-stage decoding. Runtime and uniform precision are outside this
experiment. A future two-P basis test is a separate configuration.

## Outcome

Both arms passed all sixteen full-layer requests. The boosted arm's
paired median weighted antiderivative RMS ratios were `0.248688`
and `0.248616` in the two independent key draws. Each clears the
one-half threshold. Its largest physical final residual error was
`2.3985e-4`, versus `4.9039e-4` for the control. The aggregate
original-model relative errors were both about `0.574%`.
[Raw encrypted observations](../../benchmarks/batch-087-activation-ladder-qualification.json) · [Bound process](../../benchmarks/batch-087-activation-ladder-qual-process.json) · [Independent review](../reviews/batch-087-independent.md)

The shared attribution record emits a default zero in
`signed_at_output_maximum`. Batch 087 measures and replays the
weighted maximum and RMS metrics.

| Quantity | Original ladder | Boosted ladder |
| --- | ---: | ---: |
| Gate log₂ scale | 34 | 36 |
| Hidden log₂ scale | 35.035639 | 37.035620 |
| Serialized key bytes | 2,301,707,262 | 2,301,707,262 |
| Total native request and response bytes | 11,010,988 | 11,010,988 |
| Maximum exposed log₂(QP) | 749.412821 | 759.412855 |

The precision margin qualifies the boosted one-P ladder as the
next full-layer control. The exposure comparison reflects the
actual primes and related keys. Uniform precision, equivalent
security, and eligible performance require separate evidence.
The implemented operation is native CKKS scale allocation for
this particular blocked polynomial.
[Receipt replay](../../benchmarks/batch-087-activation-ladder-replay.json) · [Full RNS CKKS](https://eprint.iacr.org/2018/931)

The full local `tools/verify.sh` gate and the pinned standalone
kernel check passed on Darwin ARM64 with Go 1.25.2 and Lean 4.29.1.
The full-ring Go run and artifact replay also passed with the
source digest and exact executable hash checked.

Next test the two-level shorter commuted ordering with both affine
branches at `2^34`. Enlarge the product primes to preserve the
inverse-root scales and boost the second join to `2^36`. Keep the
new antiderivative ladder and directly check the first affine and
product boundaries before timing.
[Exact proposed prime geometry](../continuation.md)

## Reproduction

```sh
mkdir -p .check/b087
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b087/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 087 qualification
python3 -m experiments.stories_activation_ladder_replay --check-current-sources \
  | diff - benchmarks/batch-087-activation-ladder-replay.json
```
