# Batch 127 · Fuse the paired cubic and encrypted value action

Frozen 2026-12-03 KST after B126 and before new encrypted
sampling. The `(113,257)` bundle passed all coefficient
products with two field-specific raw RGSWs. Test whether the
same lookup can reach a real projected value consumer.

Use all eight model heads and selected features `0,20,37,52`
of the pinned two-token Stories260K fixture. Use the three
token pairs `(259,421)`, `(169,160)`, `(416,457)`, two fresh
key draws, and a warmup built from `(349,472)`. Share the
initial TFHE short ciphertexts, one field-independent ring
switch and the native secret within each paired run. Both
native field interpretations use `Q=70368744210433`,
`P=4398046150657`, `N=8192` and scale `−Q mod p`.

Within each pair of coefficients the left ciphertext is
embedded at stride four. For a projected value difference
`D_f=U_f−V_f`, prepare two encrypted raw RGSW polynomials:

`B₀(X)=Σ_j D_j (S³ X^j + S² G X^(j−4))`,

`B₁(X)=Σ_j D_j (S G² X^j + G³ X^(j−4))`,

where `j=0…3`, `S=512`, and the coefficients are centered
in the particular field. Treat `X^(j−4)` as `−X^(8192+j−4)`.
In each product, the selected coefficient `j` sees only
the first two stride positions of the corresponding left
tile. Adding the two products yields `D_j` times the full
cubic. Sum across all eight heads and add the accurately
encoded encrypted mean in the same four positions.

The paired baseline uses two independently encoded lookup
tiles per field. The bundled arm uses two lookup tiles in
total and projects them by `B/p` after degree raise. Both
arms use the identical realized field-specific right-hand
gadgets and encrypted means. They execute two external
products per head per field and use no Trace or
relinearization in the contraction. Rotate execution order
by pair and draw. Charge actual issued rows, serialized
prepared operands, projection and every online head.

Require exact selected coefficients in both left tiles,
each head's weighted contribution, and both final field
outputs. Account for the actual selected address per head
and replay the clear integer result beforehand. A modulus
product of 29,041 cannot represent the full projected
numerator. This experiment certifies no real decoded
attention output, other feature blocks, dynamic preparation,
or matched whole-workload advantage over the B110 CKKS
reference. Its purpose is to exercise the fused value action
under the previously passing two-field bridge.
[Selected value layout](122-strided-value-screen.md) · [Passing product profile](126-field-multiplication-carry.md) · [Frozen complete reference](109-modular-value.md)

## Outcome

Across six packets both arms pass all 384 selected coefficient
words and all 384 individual weighted-head words. Separate
lookup passes all 48 final residues. Bundled lookup passes
46 of 48, with two adjacent-integer misses in field 257 on
draw 0. The final signed errors are +0.52430 and −0.80136
decoder cells at `(259,421)` feature 0 and `(416,457)` feature
37. Each individual head error fits its rounding cell. The
independent replay sums their signed phase errors and finds
that the mean encryption contributes less than `2.1e-11`
cells in these two cases. The final addition needs its own
error budget. Rescheduling additions without changing the
phase arithmetic keeps the same errors.

The bundle reduces rotations and raises from 32 to 16,
retaining 32 external products. The complete four-feature
two-field modular cut has diagnostic medians 934.880 ms
separate and 479.282 ms bundled (paired ratio 0.51322).
The bundled measurements fail the declared gate. Both use
17,086,588 bytes of prepared input per request and one
124,125,320-byte reusable key collection. The input includes
32 RGSWs, eight short ciphertexts, and two native encrypted
means. Issuance and diagnostic decoding are outside online
timing. The two live fields are insufficient to center any
of the 24 exact clear projected numerators in this roster.
The debt is a gated head fold and enough width to return real
features, with the full cost of prepared operands charged.
[Raw](../../benchmarks/batch-127-prepared-field-value-raw.json) ·
[Exact replay and failed residues](../../benchmarks/batch-127-prepared-field-value-replay.json)
