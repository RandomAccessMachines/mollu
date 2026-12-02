# Batch 063 no last-rounding repair on the observed fourth-power states

At fixed input to the fourth power, moving the multiplication
by T inside its final component rounding cannot repair any of
the three observed projected failures. The per-coefficient
physical correction has absolute value below `2^63.15` even
with the worst ternary secret norm. Each measured centered
residual maximum is near `2^149` and exceeds the exact
decoding window by far more than this correction. The exact
integer gate rejects every field. The checkpoint precedes
relinearization and is independent of terminal wire format.
[Frozen correction and hypothesis](../batches/063-bgv-quantizer-order.md) · [Integer replay](../../benchmarks/batch-063-rebalanced-quantizer-check.json) · [Independent review](../reviews/batch-063-independent.md)

The rounding-order identity passes 63,503 small signed cases.
Lean verifies the modular-distance argument on arbitrary odd
positive Q at the declared T and representative hypotheses.
If the alternative could decode correctly, coprimality would
force the wrap count to be a multiple of T. This would give
another lift of the original residual closer than its centered
representative permits, even after charging the full change
budget. Invertible batching and mod-T scale make one failed
coefficient enough to preclude an exact vector.
[Phase correction proof](../../Mollu/BGVPhaseCorrection.lean) · [Native decoding](../../Mollu/BGVDecode.lean)

This is an exact certificate on archived phase differences.
It uses the exact centered integer quotient and a coefficient
ℓ₁ convolution bound. At a public midpoint the pinned
binary64 carry can shift the centered result by one Q.
Independent review verifies that a widened exclusion still
holds on the archived samples under the modeled one-unit
coarse quotient and native decode allowances. The Lean
statement retains its exact representative premises. The
exclusion fixes the incoming tensor and the earlier circuit.
No changed-kernel encryption or timing was collected for this
last-rounding proposal. A new activation or phase representation
would need to change the input to the failing tensor.
[Source quantizer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1050) · [Archived ciphertext experiment](batch-060.md) · [Measured midpoint witness](batch-064.md)

```sh
python3 -m experiments.rebalanced_bgv_replay \
  | diff - benchmarks/batch-063-rebalanced-quantizer-check.json
```
