# Batch 085 physical-slot FFN error attribution

Frozen 2026-12-03 after the Batch 082 rejection and before this
diagnostic. Use the sequential one-P bank, twenty corrected Q
primes and the unchanged 64-diagonal W2 quotient. On two fresh
independent draws replay tokens `128,304,340,0`. The first token
produced the earlier violation. The other tokens retain high and
ordinary ranges. This selected set is for attribution.

Take full physical decodes of the normalized FFN input, complex
gate, antiderivative and level-zero W2 output. Let `A` be the public
complex W1/W3 map, `F` the frozen antiderivative, and `T` the actual
quotient down map, including periodic fold and imaginary extraction.
Apply `A` and `T` by their mathematical slot addresses, independently
of the encoded masks. Full-slot rotations wrap over 16,384 slots.
The public weights repeat with a period of 256.

Use the following telescoping sequence, with `x0` the clear fitted
normalized input, `x` its physical CKKS decode, `g` the actual gate,
`h` the actual activated ciphertext's decode, and `y` the decoded down
output. Retagging made the CKKS normalized handoff equal to `64*x` in
decoded units. Divide the decoded vector by 64 in the reference.

1. `T(F(A(x0)))`. Test its agreement with the frozen fitted result.
2. `T(F(A(Re(x))))`. Isolates the decoded real-input displacement.
3. `T(F(A(x)))`. Adds the inherited imaginary-input displacement.
4. `T(F(g))`. Adds the paired projection's backend error.
5. `T(h)`. Adds the antiderivative evaluator's error.
6. `y`. Adds the down-map and extraction backend error.

Record maxima and RMS by term across all physical slots, terms at
the worst observed feature/slot, and the checked telescope closure.
The order assigns cross terms to the later term. This is binary64
diagnostic attribution on realized operands. A real-projection
counterfactual discards imaginary input displacement while holding
later residuals fixed. An actual conjugation changes the encrypted
transcript and later residuals, so it requires its own favorable
predictive evidence and paired test. Report useful failures. Time
and uniform parametric error certification are outside this batch.
[Failed shared-basis validation](082-matched-first-layer-special-basis.md) · [Quotient address rule](079-output-residue-quotient.md)

## Outcome

The eight requests on two fresh one-P draws had physical output
errors between `2.466e-4` and `4.487e-4`. The archived failing keys
were not retained. This diagnostic observes similar unqualified
FFN margins on fresh ciphertexts. The clear rotation-address
oracle and the signed telescope both agree within `1.78e-15`.
[Raw diagnostic](../../benchmarks/batch-085-layer-attribution.json) · [Bound process](../../benchmarks/batch-085-layer-attribution-process.json) · [Replay](../../benchmarks/batch-085-layer-attribution-replay.json)

| Term in output units | RMS range over eight requests |
| --- | ---: |
| Real normalized-input displacement | 5.60e−7 to 2.90e−6 |
| Inherited imaginary displacement | 7.36e−6 to 2.38e−5 |
| Packed gate backend | 1.22e−5 to 3.22e−5 |
| Antiderivative backend | 4.70e−5 to 5.84e−5 |
| Down map, real extraction and fold | 2.02e−6 to 2.08e−6 |

Antiderivative evaluation is the largest term by RMS and at the
worst physical slot in all eight requests. Removing inherited
imaginary displacement while holding later residuals fixed reduces
the error maximum in six requests and increases it in two. The
counterfactual changes zero acceptance decisions. Adding conjugation
to the handoff has no supported adoption case in this sample. Repair
precision inside the blocked antiderivative before revisiting the
suffix key bank or adding real projection.
[Qualified precision intervention in Batch 087](087-antiderivative-scale-ladder.md)

## Reproduction

```sh
mkdir -p .check/b085
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b085/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 085 qualification
python3 -m experiments.stories_layer_attribution_replay --check-current-sources \
  | diff - benchmarks/batch-085-layer-attribution-replay.json
```
