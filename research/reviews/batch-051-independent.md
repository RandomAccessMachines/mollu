# Batch 051 independent exact-basis and transfer review

The degree-six transfer closes at the original full-block
fidelity gate. I replayed both paths directly from the captured
binary32 inputs and matrices. On the 256 fresh rows the separated
polynomial gives 0.7773% aggregate and 27.0000% worst-row error.
The complex step gives 0.7785% aggregate and 25.5397% worst row.
Both exceed the 15% limit at held-out row 162. Removing previously
seen features preserves both failures. The exact step is a smaller
perturbation at this profile. Its sampled worst-row drift is 1.9564%
of the original model output. The archived disposition correctly
stops the full encrypted experiment before benchmarking.
[Frozen protocol](../batches/051-complex-step-ffn.md) ·
[Transfer receipt](../../benchmarks/batch-051-stories-ffn-transfer.json)

## Integer basis and capacity

For `i ≥ 1`, the central basis term is
`2G² ∏_{j=1}^{i−1}(G²−j²)/(2i)!`.
Factoring the common consecutive product from the two binomial
terms `choose(G+i,2i)` and `choose(G+i−1,2i)` leaves the
factor `(G+i)+(G−i)=2G`. The common product includes the
remaining factor `G` and pairs `(G−j)(G+j)`. Generalized
binomial coefficients at negative integer top are integers via
`choose(a,k)=(-1)^k choose(k−a−1,k)`. The basis is therefore
integer-valued on signed integer gates. The fixed divisor from
the degree plus one consecutive samples is valid by integral
forward differences and the Newton basis. It is one for both
selected encodings.

I recalculated every exact numerator from the quantized weights
and features, using explicit polynomials with denominators 12 and
360 for the nontrivial central terms. The width maximum in both
arms is at combined row 345, coordinate 51. Its distance from
the frozen calibration center is 3414059429837278242457218206032
for the power basis and 26679689085652139610172169990 for the
central basis. Thus the required widths are 103 and 96 bits.
For this entire 512-value output column I independently compiled
the fractional basis terms by modular inverses and recovered
the signed values by incremental CRT. The recorded 50-bit caps
give three lanes and two lanes respectively, with every inspected
value matching. Two 50-bit moduli cannot cover the selected
power-basis width. At caps of 55 or 60 bits, both configurations
already use two lanes. These are capacity results for the locked
scales, coefficients and centers.

The basis conversion preserves the rational reference before
coefficient quantization. The selected rounded programs have
distinct outputs and pass calibration, but their fresh worst-row
errors are 28.9355% and 29.8553%. The capacity reduction therefore
survives an exact encoding check independently of the failed
fresh model contract. An encrypted comparison would require a
passing model and evidence of the noise and per-lane cost at the
selected plaintext moduli.
[Exact basis and lane receipt](../../benchmarks/batch-051-stories-ffn-exact-basis.json) ·
[Replay command](../decisions/batch-051.md#replay)
