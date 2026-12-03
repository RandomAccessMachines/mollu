# Batch 164 independent review

The independent reviewer parsed the pinned checkpoint separately,
applied RoPE using real sine and cosine, indexed GQA explicitly,
and formed the two-key gate with max-shifted softmax. Projecting
value differences first gives a different evaluation order from
the main reconstruction. The review covered all 16,777,216
coordinates at each rank. The large rank decisions and worst
coordinates agree. The maximum differences between finite
errors are below `2e-15`.

| Rank | Independent maximum error | Worst coordinate | Decision |
| ---: | ---: | --- | --- |
| 128 | 0.004864102922486265 | `(425,329,20)` | Fail |
| 224 | 0.0002784831768647748 | `(334,417,20)` | Pass |
| 255 | 0.000019026767091438594 | `(294,142,20)` | Pass |

The reviewer reproduced the exact rational perturbation bound and
enumerated the declared scale search independently. Rank 224 has
one feasible tuple at its first sufficient total of 63. At rank
255, four tuples pass at total 60, and the frozen tie rule picks
`(19,19,22)`. This establishes the minimum under the modeled bound.
The integer residual and energy witnesses also reproduce exactly.
For the frozen direct
representation the minimum capacity follows from the strict
centered residual condition `T > 2|r|` and the nonnegative energy
condition `T > E`. Even two 61-bit fields cannot cover the
rank-255 energy witness. The coarse rank-255 upper bound fits
three fields under the B082 prime ceiling. The corresponding
rank-224 upper bound needs four. Neither result measures an
encrypted successor or constrains a separately justified lower
scale, earlier rounding, or a different representation.

Rank 255 uses the same padded layout and operation count as rank
224 at each field. Its observed approximation gate and ideal bound
qualify a stronger prepared control. A separate actual finite
quantization screen at lower exponents could improve capacity.
That question requires exact or enclosed accumulation, and a
fair comparison must carry the lower-scale output into the same
next encrypted operation. The packed nonlinear gain still gates
the composed comparison. The earlier B150/B153 timings stay
diagnostic. A later matched claim should use the same tracing
policy in both implementations and a reserved host.
[Specification and commands](../batches/164-rank-plateau.md) ·
[Main run](../../benchmarks/batch-164-rank-plateau.json)
