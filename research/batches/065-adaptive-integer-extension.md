# Batch 065 exact three-limb extension with a shift filter

Frozen on 2026-12-03 KST at source base `694c05dda00449768cfc1831ad5eb29c01ab79a9`, before implementing the carry or collecting timings. Test the centered coefficient conversion used at the Batch 060 three-limb boundary. The active Q primes are `4503599627124737, 562949952847873, 562949952798721` at N=8192. Compare conversion to the Batch 064 prime `1152921504606830593` and, separately, the actual three-prime tensor basis emitted by pinned BGV. Get its target list from the parameter constructor and record it. These are stage experiments. The failed exact FFN profile stays closed.
[Batch 060](060-rebalanced-bgv-ffn.md) · [Batch 064](064-reciprocal-crt-carry.md) · [Pinned stock conversion](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L177)

## Arithmetic

Let S=2^64, Q=q₀q₁q₂ and h=⌊Q/2⌋. Work with canonical shifted limbs `aᵢ=(xᵢ+h) mod qᵢ` and normalized limbs `yᵢ=aᵢ·(Q/qᵢ)⁻¹ mod qᵢ`. Define `Z=Σ yᵢ(Q/qᵢ)` and the unsigned carry `⌊Z/Q⌋`. The target answer is `Z−⌊Z/Q⌋ Q−h mod p`. The product sum is accumulated in 128 bits and reduced once modulo each p, with a precomputed correction for each carry. The pinned backend already performs lazy product accumulation and a final Montgomery reduction.

Each source prime `qᵢ < 2^mᵢ` uses its own ceiling exponent. With `wᵢ=2^(64−mᵢ)`, the integer `wᵢ yᵢ` is a directed lower estimate of `S yᵢ/qᵢ`, with error strictly below `S−wᵢ qᵢ` for `0≤yᵢ<qᵢ`. Put `B=Σ(S−wᵢ qᵢ)`. Sum the shifts and accept the carry if the open upper endpoint with width B cannot cross the next integer. Otherwise refine using the Batch 064 reciprocal estimate of width six. Qu and Xu §3.1 estimates a rounded carry using a common near-power-of-two modulus and gives a probability bound in Theorem 1. This filter uses a directed enclosure with each source exponent, then refines exactly on every ambiguous input. Shift approximations, CRT projections, and word Montgomery reduction have prior art. Novelty is provisional.
[Qu–Xu §3 and Theorem 1](https://eprint.iacr.org/2024/417.pdf#page=7) · [Halevi–Polyakov–Shoup](https://eprint.iacr.org/2018/117) · [Batch 064 proof](../../Mollu/ReciprocalCRT.lean)

If the refined lower word `r` has `r+6>S` and high word k, put `z=Z−(k+1)Q`. The refined interval gives `|z|<6Q/S`. Use the two smaller source moduli u,v. The checked inequality `12 q_omitted≤S` gives `2|z|<uv`. Since `z mod u,v` are the original shifted residues, a two-digit mixed-radix lift gives the sign, and the exact carry is k for negative z and k+1 otherwise. Compare digits to `(u−1)/2,(v−1)/2` in high-first order, including zero and the midpoint. This exact branch needs one modular product, no extra modulus, no bigint in the hot path, and no full three-limb reconstruction. Word-layout assumptions and the branch's execution metadata remain separate from its arithmetic proof.

Freeze two Lean targets over `ℤ`. The first takes all denominators and the shift weight positive, the defect positive, and `0≤y<q`. The second assumes a signed reconstruction of the stated residue class and a valid open enclosure. It proves both endpoint choices. Existing `carry_of_guarded_interval` proves acceptance in the non-ambiguous cases.

```lean
theorem shift_interval
    (scale q weight y : ℤ) (q_pos : 0 < q) (weight_pos : 0 < weight)
    (defect_pos : 0 < scale - q * weight) (range : 0 ≤ y ∧ y < q) :
    q * (weight * y) ≤ scale * y ∧
      scale * y < q * (weight * y + (scale - q * weight))

theorem carry_from_two_limbs
    (scale pair omitted size k r Z z : ℤ)
    (scale_pos : 0 < scale) (pair_pos : 0 < pair) (omitted_pos : 0 < omitted)
    (size_range : 0 < size ∧ size ≤ scale) (r_range : 0 ≤ r ∧ r < scale)
    (ambiguous : scale < r + size) (closeness : 2 * size * omitted ≤ scale)
    (lower : (pair * omitted) * (scale * k + r) ≤ scale * Z)
    (upper : scale * Z < (pair * omitted) * (scale * k + r + size))
    (z_lower : -pair < 2 * z) (z_upper : 2 * z < pair)
    (residue : pair ∣ z - (Z - (k + 1) * (pair * omitted))) :
    Z / (pair * omitted) = if z < 0 then k else k + 1
```

## Comparison and stop rule

Compare stock Lattigo `ModUpQtoP`, a fused binary64 control with the same batching and target dot product as the candidate, the reciprocal plus two-limb branch, the shift/refine/two-limb candidate, and a fixed-work three-digit exact mixed-radix control. Use canonical coefficient input and compare output coefficients modulo p, including a reduction of stock's lazy range if needed. The exact mixed-radix extension independently obtains the same centered value and has no adaptive carry. Keep reusable parameter preparation and reference checks outside timing. Include native scratch and conversion from coefficient-array input through target-array output. Apply the same target transforms to two prelifted components in a separate stage trial if the fastest exact kernel clears this boundary. The tensor's phase, keys, noise distributions and modulus chain are otherwise unchanged.

Use checked public midpoint vectors, including `r=S−6` at the inclusive guard, and uniform residue polynomials. Time separate full 8,192-coefficient polynomials for each cohort with prebuilt Go binaries, one worker, and balanced forward/reverse schedules. For each shape gather ten blocks per cohort, two disjoint warmups of every path, and enough predeclared repeated calls per block for stable timer resolution. Verify exact integer references and record guard counts outside the elapsed span. Preserve full raw samples, order, seeds, allocation, actual target primes, tool versions and process evidence. Stock may fail the exact boundary gate. Its timing remains an approximate control in that cohort. Workload comparisons use the same shape, inputs, and exact or explicitly approximate output contract.

Advance the winning exact stage only for a median latency at least 5% below stock across the ordinary held-out polynomials, with the same direction in at least eight of ten blocks, independent exact agreement in every cohort, and no greater coefficient footprint. Compare its ordinary and midpoint results against fixed-work mixed radix. Failure on either arithmetic gate or on stage timing closes the current performance candidate without starting a full FFN run. This kernel supplies no joint security or leakage conclusion and does not estimate midpoint frequency in model execution.
