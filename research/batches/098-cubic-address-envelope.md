# Batch 098 wider address envelope for the unchanged cubic table

Frozen on 2026-12-03 KST after observing the Batch 097 address
miss and before evaluating the new enclosure. Keep every integer
table coefficient, address and cryptographic sample unchanged.
Test whether a sharper fourth-derivative bound certifies a clear
approximation for `|g-c|≤1/2` around the selected bin center
`c`. The original one-bin admission result remains in Batch 097.
This is a separate analytical extension and a retrospective
calculation on those samples. Fresh encrypted evidence would
be needed to confirm a new sampled gate.
[Original protocol](097-interleaved-cubic-lookup.md)

For centered sigmoid let `y=2(sigmoid(x)−1/2)`. Differentiate
four times to get `y(1−y²)(2−3y²)/4`. On each of 1,024 equal
subintervals `[a,b]` of `[0,1]`, its absolute value is at most
`b(1−a²)·max(|2−3a²|,|2−3b²|)/4`. Use exact rationals to take the
maximum. For the unchanged nodes `±3/8, ±1/8`, the absolute
interpolation product on `[-1/2,1/2]` is the maximum at
`z=0, 5/64, 1/4` of `|(z−9/64)(z−1/64)|`, with `z=(g-c)²`.
Multiply by the derivative bound and divide by `4!`.
Add the same compensated coefficient rounding applied to the
wider interval and the exact outward rounding of the previously
measured gap discrepancy. For any clipped tail used on this
interval the original gap magnitude is at least `93/8`.
Enclose the tail by a positive-term series for the exponential.
Check the newly reachable signed cell −78 against the folded
tail. Keep the original complete `5e-4` feature budget.

For each archived execution, independently test the exact
gap-to-center distance and charge the realized cubic decoding
residual against the new remaining sensitivity-weighted margin.
Unobserved word errors, cryptographic address tails, arbitrary
future model inputs and the return path remain separate.

## Outcome

The exact enclosure gives a fourth-derivative limit of
`72056074201785/562949953421312`, about 0.127997. The wider
condition bounds clear feature error by `4.56430e-4`,
leaving `4.3570e-5` for the sensitivity-weighted realized
retained cubic error under the same gate. The largest observed
gap-to-center distances were 0.374024 and 0.375326. The original
miss lies within the wider interval. In both draws only the
three-digit degree-1,024 bank clears the retrospective complete
noise budget. Its charged errors are `2.75230e-5` and
`2.16353e-5`. The proof is about the clear error conditional
on the address, plus a recomputation of previously measured
residuals. The new margin still needs fresh ciphertext evidence
and does not bound cryptographic tail probability.
[Exact enclosure and retrospective results](../../benchmarks/batch-098-cubic-address-envelope.json)

```sh
python3 -m experiments.stories_cubic_address_envelope \
  | diff - benchmarks/batch-098-cubic-address-envelope.json
```
