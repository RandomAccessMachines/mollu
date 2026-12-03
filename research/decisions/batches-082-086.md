# Decisions from the whole-layer basis, depth and error experiments

**The basis and depth comparisons are closed at their frozen
precision gates.** The workload is one pretrained Stories260K
first layer at position zero with both RMS normalizations, both
residuals, the fitted FFN and ordinary encrypted output. Its single
causal key makes the attention map linear.
[Fixture and fitted graph](../batches/074-first-layer-refit.md)

| Batch | Decision |
| --- | --- |
| [082](../batches/082-matched-first-layer-special-basis.md) | Native two-P row packing saves 45.65% serialized key bytes, with extra prepared storage and roughly 52 extra bits exposed. Both banks pass 15 of 16 and first fail the FFN on the same token and draw. Neither qualifies for timing. |
| [083](../batches/083-commuting-rms-affine.md) | The exact commuted schedule removes two Q levels and reduces native total wire 9.52%. The tested scale split gives zero of 16 passes. The conditional row-error theorems and measured key geometry survive. |
| [084](../batches/084-grade-projected-continuation.md) | Close the exact single-monomial grade-projected table with a base ternary secret. The independently checked finite table has too many distinct coefficient orbits to retain the required base degree under that model. |
| [085](../batches/085-full-layer-error-attribution.md) | The antiderivative backend dominates both RMS and the worst-slot signed error on eight fresh requests. An idealized real handoff changes zero acceptance decisions. |
| [086](../batches/086-two-private-token-rank.md) | Truncated SVD through rank 128 misses the output gate on the full 512² token-pair set. At the best tested rank the maximum is `4.8641e-3` against `5e-4`. Direct exact integer continuation also needs more than one CRT lane. Close the tested branch before encryption. |

The two-P storage saving and two-level wire saving are different
configurations. Each has its own QP inventory and sampled failure.
The observed process peaks include both arms and trusted diagnostics.
Uniform complex precision, joint related-key security, semantic
backend refinement and eligible whole-layer timing remain open.
[Local verification](../reviews/batches-082-086-verification.md)

The next encrypted intervention increases the blocked antiderivative
scale while preserving its exact fitted polynomial and final output
scale. Choose wider rescale primes near the chosen dyadic multiple,
charge their exact QP exposure, and retain the projection and down
geometry. Hold the final `5e-4` physical gate and both model gates.
Qualification on fresh draws precedes timing. A later adoption attempt
for the short schedule requires separate affine/product attribution.
[Qualified follow-up](../batches/087-antiderivative-scale-ladder.md)
