# Decisions on the wider-energy scalar boundary

| Batch | Discriminating evidence | Decision |
| --- | --- | --- |
| 279 | Lowering the energy modulus to `16580609` preserves the sampled residuals. Both model charts fail the `5e-4` gate even with the ideal 64-automorphism fold. | Reject this producer. Feature switching alone cannot rescue these inputs. [Native and ideal phases](../batches/279-reduced-energy.md) · [Independent replay](../reviews/batch-279-independent.md) |
| 280 | At ring degree 16384, two same-address pairs force disjoint slope constraints on a shared affine correction. The compatible witness pair at 32768 already prices a 4 GiB direct seeded bank in the stated model. | Reject the short-ring direct phase-address contract. The larger exact witness test does not establish full-chart accuracy. Reopen only with changed extraction or correction mechanics. [Exact witness](../constructions/coefficient-address-rms.md) · [Independent review](../reviews/batch-280-independent.md) |
| 281 | The wider energy modulus and new paid multiplier pass both native producer layouts under two independent draws. Worst model chart error is `1.940e-4`. The separate high public CtS probe encodes all diagonal arrays nonzero. | Retain the sampled producer at unchanged packet and bank sizes. Qualify encrypted CtS and native scalar precision separately. [Producer and public encoding](../batches/281-wide-energy.md) · [Independent review](../reviews/batch-281-independent.md) |
| 282 | Both native paths reach the expected levels and scales at F = 2²⁰ and miss the complex gate. Even decoded input error exceeds the gate under the clear inverse. The zero-mask evaluator introduces its own sine discrepancy. | Reject the frozen scalar. Trace the native cosine and each double angle separately on a feasible profile. [Native result and replays](../batches/282-fresh-scalar.md) · [Independent review](../reviews/batch-282-independent.md) |
| 283 | The twelve distinct scalar primes need at least 244.0567 bits at F ≥ 2²⁴ with inverse output scale ≤ 2³³. At B281's fixed endpoints the adopted screen allows at most 241.0039 bits. | Close replacement or reordering of only those primes under the strict stock model. Try the CtS-only prime as the next degree of freedom and require a public round-trip before issuing high keys. [Exact certificate](../batches/283-scale-budget.md) · [Independent derivation](../reviews/batch-283-independent.md) |

These batches measure no runtime comparison. They leave uniform
complex precision, joint key security and actual encrypted CtS
through the normalized join open. The certified catalog stays
empty. [Next experiment](../continuation.md)
