# Batch 085 independent review

## Physical-index and attribution scope

The pinned CKKS Galois element for positive rotation `k` reads
physical slot `i+k` at destination `i`. Each encoded 256-slot mask
repeats across the 16,384-slot physical orbit. In the native BSGS
implementation, the plaintext mask for offset `g+b` is prepared
with rotation `-g`, multiplied by the baby rotation `b` and then
rotated by `g`. At destination `i`, these steps recover the original
mask at `i` and read the input at `i+g+b` in the full orbit. The
W1/W3 offset `(feature-hidden) mod 64` and the W2 quotient offset
`(hidden-feature) mod 64` in the reference use those same addresses.
The two final folds `I+R64` and `I+R128` expand to four physical
reads at shifts 0, 64, 128 and 192. The real extraction is the
imaginary coordinate divided by `ComplexStep`, which commutes with
the real-valued W2 masks and folds. [Rotation convention](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/params.go#L246) ·
[BSGS encoding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go#L241) ·
[Attribution implementation](../../experiments/quantized/stories_layer_attribution_test.go)

I checked the unfactored projection and per-edge quotient fold
against literal width-eight BSGS operations on 1,024 Gaussian-integer
slots, across four copies of the 256-slot public orbit. The input
and folded output were nonperiodic across copies. Each exact
integer result agreed, including addresses crossing an orbit
boundary. The encrypted run compares the clear fitted reference and
the reported telescope within binary64 error, with both maximum
closure discrepancies at `1.7764e-15`.

The handoff decode carries factor 64 because the scale was retagged
before the real W1/W3 weights absorbed its reciprocal. The
reference divides the physical decode by 64 before comparing with
the fitted public input. Adjacent differences form an ordered
telescope. Changing insertion order would redistribute coupled
terms. All five contributions are real output-coordinate errors
after the mathematical imaginary extraction. The observed complex
error also includes the final imaginary leakage, which the
counterfactual holds fixed. The archive stores aggregate norms and
signed values at the original worst slot. Full-array recomputation
requires rerunning the trusted decode and observer.
[Frozen scenario](../batches/085-full-layer-error-attribution.md) ·
[Raw diagnostics](../../benchmarks/batch-085-layer-attribution.json)

## Independent disposition

I replayed the eight recorded samples and the bound process on
macOS ARM64. Both fresh key draws cover tokens 128, 304, 340 and 0.
All eight sampled FFN outputs pass the `5e-4` gate. The archive
contains fresh ciphertexts and contains no replay of the failed
Batch 082 draw. These observations end at the FFN output before the
final residual. For every recorded sample, the antiderivative term
has the largest RMS and the largest magnitude among the five
signed terms at the original worst physical slot. Its RMS spans
`4.698e-5` to `5.845e-5`. The down-map RMS spans `2.017e-6` to
`2.076e-6` under the same decomposition.

Subtracting the modeled inherited-imaginary displacement decreases
six sampled maxima and increases two. The median change is
`−1.030e-5`. Both the observed outputs and the counterfactual have
zero `5e-4` violations. This result treats all other measured terms
as fixed. An implemented real projection would change downstream
rounding and evaluation-key exposure. The data motivate examining
precision inside the blocked antiderivative with the existing
qualification gate. The ordering of error terms applies to this
telescope and these two draws.
[Process receipt](../../benchmarks/batch-085-layer-attribution-process.json) ·
[Replay results](../../benchmarks/batch-085-layer-attribution-replay.json)

~~~sh
python3 -m experiments.stories_layer_attribution_replay --check-current-sources \
  | diff - benchmarks/batch-085-layer-attribution-replay.json
~~~
