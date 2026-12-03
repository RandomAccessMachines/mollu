# Batch 092 independent review

## Projection semantics and key geometry

At a fixed level, native CKKS conjugation decrypts approximately
to `conj(z)+η`, where `η` includes automorphism switching error.
Adding that result to `z` and doubling the metadata scale gives
`Re(z)+η/2`. The projected imaginary component is half the imaginary
switching residual. Exact real inputs satisfy `A(Re(x))*Re(r)=A(x)*r`
for the public complex-linear `A` used by W1/W3. Restoring the real
operands leaves the fitted gate in the same coordinates. CKKS
conjugation, multiplication, lifting and lowering still contribute
error. [Frozen projection](../batches/092-real-projected-commuted.md) ·
[Conditional row theorem](../../Mollu/CommutedRMS.lean)

The projected level-seven residual is at `2*S`. W1/W3 rescaling
therefore leaves the affine result at `2*S` at level six. The
inverse root starts at `Q6`, about `2^38.000262`, then real projection
retags it at `2*Q6`, about `2^39.000262`. Their product divided by
`Q6` gives `4*S` for the required antiderivative input. The gate's
lower primes and the final W2 geometry are inherited from Batch
088. The root is evaluated at one quarter of the earlier B088
target. The intervention includes both projections and this scale
change. An observed improvement would cover their combination.
[Earlier profile and failure](batch-088-independent.md)

Both new conjugations and real extraction reuse the one native
Galois element 65535. Its maximum consumer level rises from one to
seven. For one P limb this increases its gadget from two rows of
three limbs per component to eight rows of nine limbs per
component. The upgrade adds exactly 34,603,008 coefficient bytes
and 34,604,352 native serialized bytes. The resulting short bank
has 242 RNS rows, 2,062,548,992 coefficient bytes and 2,062,624,254
serialized bytes. Its precomputed coefficient payload is 452,984,832
bytes and its native round trip 9,962,380 bytes. Relative to the
sequential B087 control, serialized keys and round trip are smaller
by 10.39% and 9.52%. The projected key's own exposed Q prefix grows
even though the short profile's largest QP product remains fixed.
Correct native size accounting and concrete security are separate
questions.

## Same-input witness and timing contract

The two primary arms use separate encrypted packets from the same
public fixture row. Within a draw they share the underlying ternary
coefficient secret, lifted into each Q list. The original commuted
witness for token 128 runs on the short arm's exact input ciphertext
and the same evaluator holding the cap-seven bank. The input digest
is verified after both circuits. This compares the projected and
unprojected schedules with the actual ciphertext and realized key
material fixed. It leaves the projection and compensating root scale
change coupled. The original witness can exceed the error gate while
the primary qualification passes. [Encrypted runner](../../experiments/quantized/stories_projected_commuted_test.go)

The source records the attention product before turning it into the
residual and takes both local join diagnostics on the decoded operands
before their pointwise product. The residual projection is applied to
the input of the complex W1/W3 map. Its encoded imaginary up branch
remains in the packed gate. The inverse root is evaluated using the
existing approximate residual and then projected. The real target is
preserved by the exact rule. The observed imaginaries remain subject
to conjugation error and the actual rounding at each boundary.

The optional timing phase binds the completed qualification, source
digest and executable digest to the same binary. It reuses the B090
roster, alternating pair order, accuracy checks outside the timed
operation and descriptive CPU, wall and storage gates. Key payload,
prepared coefficient storage and whole-process peak RSS retain their
separate meanings. Process snapshots without cooperative reservation
keep any timing result diagnostic. [Prior timing protocol](../batches/090-restored-commuted-cpu.md) ·
[Independent replay](../../experiments/stories_projected_commuted_replay.py)

## Encrypted qualification result

Both primary arms passed 16/16 requests and all declared stage
checks across two fresh key draws. The sequential and projected
arms had peak full-physical final error `2.35389e-4` and
`2.82845e-4`. Both model-relative aggregates were about 0.5740%.
The imaginary maximum decreased in all 16 candidate inputs at
both measured sites. The maximum over the recorded affine inputs
went from `9.53174e-6` before projection to `1.56790e-6` after.
The corresponding inverse-root maxima were `1.69062e-5` and
`9.34885e-8`. Maximum local join residuals were `3.53374e-6` for
attention and `7.47303e-7` for the FFN gate.
[Raw qualification](../../benchmarks/batch-092-projected-commuted-qualification.json) ·
[Qualification process](../../benchmarks/batch-092-projected-commuted-qual-process.json)

| Token 128 on the same short packet and key bank | Draw 0 | Draw 1 |
| --- | ---: | ---: |
| Original commuted final complex error | 4.11531e−4 | 6.86493e−4 |
| Projected commuted final complex error | 1.99254e−4 | 2.82845e−4 |

The second original witness crossed the `5e-4` threshold after
the antiderivative and W2. Both projected witnesses passed. This
provides an observed accuracy repair for the short schedule under
the paired witness conditions. The projected primary arm preserves
the target and has a larger sampled worst error than the stronger
sequential primary arm. The two arms' native serialized banks have
2,301,707,262 and 2,062,624,254 bytes. Their round trips have
11,010,988 and 9,962,380 bytes. The qualified projected profile has
18 Q primes and `log₂(QP) = 701.413722522`, against 20 Q primes
and `759.412854519` in the sequential profile.

## Diagnostic CPU result

Both timed arms passed the final gates in all 12 pairs and all
four warmup pairs. The median paired user-plus-system CPU ratio
was `0.8888864743` and the wall ratio was `0.8889597900`. The
paired median differences were `−550.18 ms` CPU and `−549.18 ms`
wall. The commuted schedule used less CPU and wall time in every
timed pair. CPU ratios across the four independent draw medians
were `0.889874`, `0.889642`, `0.887832` and `0.888599`. The
sequential-first and commuted-first paired CPU medians were
`0.888886` and `0.889120`. Both strata have six pairs. These
descriptive observations cleared the frozen CPU, wall and storage
targets. [Raw timing](../../benchmarks/batch-092-projected-commuted-timing.json) ·
[Timing process](../../benchmarks/batch-092-projected-commuted-timing-process.json)

| Timed observation | Sequential | Projected commuted |
| --- | ---: | ---: |
| Median wall seconds | 4.94465 | 4.39781 |
| Median process CPU seconds | 4.94976 | 4.40259 |
| Median allocated bytes during evaluation | 383,150,744 | 368,458,904 |
| Median allocation count | 16,723 | 17,100 |
| Median GC count | 0 | 0 |
| Peak final complex error over timed requests | 2.05949e−4 | 2.70517e−4 |

The runner measured `8,489,304,064` bytes of process peak RSS
through setup, warmup, timing and diagnostics, with both banks
available in that process. The observer recorded 351 snapshots and
reported other active tasks with `reservation=false`. The campaign
is ineligible for confirmatory timing. Runtime with an exclusive
reservation, per-arm measured residency, uniform precision and
security normalization remain open. Neither the two added
conjugations' individual cost nor the contribution of each modulus
change is isolated by the full server timer.

I matched both raw archives to the actual source and executable
hashes on macOS ARM64 with Python 3.12.10 and Go 1.25.2. I also
recomputed the median ratios from integer time counters and matched
the original-model energies to the public fixture for all 34
qualification executions and 32 timing or warmup executions. An
acceptance mutation check rejected twelve fabricated cases involving
the witness, diagnostics, keys, packet order, both modes' accuracy,
qualification binding and reservation. This review replayed the
recorded run and performed no separate encrypted campaign.

~~~sh
set -o pipefail
python3 -m experiments.stories_projected_commuted_replay --check-current-sources \
  --timing benchmarks/batch-092-projected-commuted-timing.json \
  --timing-process benchmarks/batch-092-projected-commuted-timing-process.json \
  | diff - benchmarks/batch-092-projected-commuted-replay.json
~~~
