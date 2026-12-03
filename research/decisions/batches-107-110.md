# Decisions from Batches 107–110

The prepared three-field BGV continuation is viable on held-out
encrypted inputs. Reusing the existing torus output as its input
fails at the field-width and noise boundaries. The native CKKS
control now runs through the encrypted value product and head fold,
so the next candidate must compete at least through that boundary.

| Batch | Decision |
| --- | --- |
| [107](../batches/107-modular-attention-width.md) | The selected unreduced projected attention needs 59 signed bits at denominator `2^57`. The finite peak is `4.622e-4`. A reachable same-input witness excludes exact polynomial widening in the same torus word. Two different complete outputs collide in the only field surviving the strict first-cell screen for the old dyadic layout. |
| [108](../batches/108-torus-residue-bridge.md) | Proportional transport plus an actual ring switch and native Trace decodes all 752 sampled coefficients at `p=786433`. Fixed-scale doubling fails on 34 lanes, and one source address miss rejects the combined source gate. The larger field fails chiefly after Trace. One prime cannot cover the selected output range. |
| [109](../batches/109-modular-value.md) | The tested two-field and first packed attempts fail. A rebalanced three-field chain and a prepared `(1,gap)` operand let both schedules finish exactly on the held-out output. The packed suffix saves 22.22% of the serialized bank versus exact Horner and has a 0.9580 paired median diagnostic CPU ratio. Its fresh ciphertext inputs and field scales require a separate bridge. |
| [110](../batches/110-packed-attention-control.md) | The tuned stock CKKS path completes the full encrypted prepared-input cut at Q12, with `2.900e-4` peak complex feature error and `2.710 s` diagnostic median per packet. Record this as the paid nonlinear gate and value-fold control. |

The packed BGV cut uses `3,670,992` serialized key bytes and
`41.738 ms` median diagnostic CPU for a packet after the lookup
coefficients exist in compatible fields. The CKKS cut uses
`506,480,638` key bytes and pays its nonlinear gate. The detached
three-field BGV and one-field torus runs cannot be composed by
adding their timings or key counts. Their field, lane layout,
scaled noise, and successor contracts differ. The actual complete
joint evaluation-key security and uniform output precision remain
open for the modular path.

Batch occupancy changes the next cost gate. At the observed
`~55 ms` local per-head lookup rate, the serial eight-head work
corresponds to roughly `0.44 s` CPU per unique pair, or `3.5 s`
for eight distinct pairs. The latter already exceeds the measured
CKKS cut before bridge work. These are projections from separate
diagnostics. The next candidate should first qualify on one
unique pair, and separately show shared work across queries
before claiming a batching advantage.

The next discriminating test is a wide-integer modular output in
one digit-decomposed BFV carrier. Price a dense dGSW baseline and
a sparse independent-coordinate program with the existing torus
rotation bank. Its first encrypted product with the retained
quantized gap must preserve exact projected numerator information
on the tested domain, including the deliberately omitted-tail
error. That result will determine whether to implement a whole
balanced cubic and value product.
[Finite independent review](../reviews/batch-107-independent.md) · [Encrypted evidence review](../reviews/batches-108-110-independent.md) · [Verification](../reviews/batches-107-110-verification.md) · [Continuation](../continuation.md)
