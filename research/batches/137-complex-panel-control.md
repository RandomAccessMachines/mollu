# Batch 137 · Complex CKKS control with paired real outputs

Frozen 2026-12-03 KST after the B135 diagnostic and before
collecting this control. In B135 C, the same real-valued
encrypted gate is multiplied into each of two real value
panels. Standard complex CKKS can put the panels in the
real and imaginary parts of the same slots. For ideal real
`g`, the product `(a + ib)g` yields `ag + i bg`. Pair feature
`f` with `f+32`. Use one evaluated gate, one encrypted
value product, one rescale at the fold and three head
rotations. The complete polynomial remains the B135 P47.

The fixed gap, value and mean inputs are the B132 32-query
roster and disjoint warmup. Keep the B135 ordered Q12–Q19,
one-P basis, coefficient archive, scale and level. Compare
standard complex degree 16,384 (E) with native real
conjugate-invariant degree 16,384 (D). Both consume and
produce three and one ordinary ciphertexts, respectively.
Use the same serialized representation and cap each
consumed key at the current level. Require finite degree-one
Q0 scale-`2^34` batched ciphertexts. The decoded scalar
feature errors for both parts of every physical slot must
each be at most `1/2000`. D keeps its prior complex gate.
Record the component and joint errors. If the gate carries
imaginary error `b`, that error contributes `-b d_1` and
`b d_0` to the paired real products, in addition to ordinary
local rounding.

Use four fresh key blocks, `D E`, `E D`, `D E`, `E D`.
Run one 32-query packet on each arm with the separate
warmup. Keep the B135 thread, GC, timing, source and wire
policy. This is a priced terminal control. The two arms
have different ring/embedding structures and security
estimation remains open. An ordinary downstream nonlinear
layer must price extracting or processing the paired parts.
Retain the faster qualifying control and describe timing
as diagnostic unless a confirmation window is established.
Five percent paired median speedup and consistency across
blocks are the prior practical threshold.

Complex packing for multiple real quantities is established
prior work. Here the shared intended-real gate allows the
ordinary complex multiply to evaluate two real products.
[DuetFHE §II-B](https://arxiv.org/html/2611.29350v1#S2.SS2) · [Native-real control](135-feature-panel-spec.md)
