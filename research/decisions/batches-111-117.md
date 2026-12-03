# Decisions from Batches 111–117

The asymmetric operator and semantic coefficient pairing turn
the wide-integer cubic into an executable encrypted gate from
prepared gap powers. The cheaper ordinary affine multiplication
fails first on the measured input noise, even with full planes.

| Batch | Decision |
| --- | --- |
| [111](../batches/111-digit-lookup.md) | Reuse one blind-rotation bank for the coordinate planes. Clean guarded packets decode correctly on the tested lookup. Interleaving two *coordinate planes* leaves the selected coefficient usable but corrupts whole-ring messages. Independent exact short-lift witnesses reject shorter guards despite correct individual decodes. |
| [112](../batches/112-digit-product.md) | Ordinary signed RNS multiplication agrees with the bigint oracle. It fails the product on all 36 valid leaf pairs from the actual native lookup. Quiet encrypted controls pass. Full lookup coordinates still carry amplified error. |
| [113](../batches/113-coordinate-product.md) | Applying carry weights after unweighted convolution lowers 48-bit radix-15 CRT from three primes to two with identical output. The diagnostic paired CPU ratio is 0.515. Both exact kernels fail to fix the actual masked products. |
| [114](../batches/114-asymmetric-digit-product.md) | Prepared GGSW digits avoid large lifted-mask factors. The guarded and full radix-10 clean products are exact in every tested coefficient, with less than `0.007` sampled selected-cell error. The radix-15 and shorter windows miss some gates. |
| [115](../batches/115-paired-horner-step.md) | Interleave two *semantic coefficient messages* consistently across the digit planes. The first paired Horner step halves rotations and has a paired median CPU ratio near 0.50 against separate lookup, with the same inputs, BSK and prepared gap. Every observed useful even coefficient is exact. |
| [116](../batches/116-prepared-cubic.md) | Retable public scale factors and combine two semantic tiles with prepared `G`, `G²` and `G³` in parallel. All eight outputs match the entire encrypted ring target after decoding. Repeated Horner is correct on the first stage for all eight and fails the final product on all eight. |
| [117](../batches/117-even-guarded-cubic.md) | Retain five low-tile planes and four high-tile planes. Against the same full prepared-power circuit, this lowers rotations from 11 to 8 and external products from 44 to 37. Every useful even coefficient is exact in all 12 paired packets. Some odd coefficients differ, so this result makes the graded consumer contract necessary. |

The full-power path charges eleven real rotations and 44
external products per head. At eight heads its observed
per-head medians project to roughly `2.46 s` of CPU before
issuance and remaining consumers. It needs ten prepared
GGSWs per head, or `1,966,400` serialized request-specific
bytes, in addition to the `123,863,080`-byte shared bank.
The guarded variant uses the same bank and input material.
Its paired median CPU ratio is `0.72875` against the full
variant, and its per-head diagnostic median is `225.024 ms`
before prepared issuance. This projects to about `1.80 s`
over eight heads. The packed CKKS run handles a different cut, including
value mixing, and its eight independent lanes make batching
a separate comparison. These intervals alone cannot decide
end-to-end time, cost, accuracy, or security.
[CKKS reference](../batches/110-packed-attention-control.md)

The unit-valued even-subring factor lets following even
operations preserve the paired plaintext result. Lean also
checks conditions for the fused CRT and clipped word product.
The guarded nonlinear path still requires generation of
prepared operands from a server-held encrypted gap and an
encrypted value consumer under an explicit layout. Test
the production of one true gap-power digit at the actual
precision before budgeting the full encrypted handoff.
[Earlier short-gap accuracy replay](../../benchmarks/batch-116-noisy-gap-projection.json) ·
[Exact guard and implementation review](../reviews/batches-111-112-independent.md) ·
[Verification](../reviews/batches-111-117-verification.md) · [Continuation](../continuation.md)
