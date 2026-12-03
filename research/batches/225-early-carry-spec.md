# Batch 225 · Quotient before the weighted carry repair

Frozen 2026-12-04 KST against
`a101335dfbaf8af7c60d9c3ab914f5296bb0c28e`. Test whether a
protected chart reaching the B220 receiver can be restricted to q
before the encrypted value product. Hold its field, realized value,
secret, and released coefficient fixed. Start with a prepared carry
to isolate the receiver. Connect a B223 ciphertext if the paid carry
and compatible key survive. A prepared carry does not establish the
protected predecessor.

## Frozen compared paths

Use physical degree 512 and the B220 basis and target signed H32 key.
At the first gate, use the two archived head/address pairs, the eight
field-and-channel slices for each head and their actual F13 differences.
Issue fresh native masks for the same ideal chart polynomials and
inject a calibrated prior raw error using the archived selected B220
error plus native noise. Include nonselected errors larger than P/2
with both signs. This is a prepared chart-error test, not the archived
rotor. Later replay the actual encrypted source on the B223 donor.
Never choose another analytic sample after a numerical rejection.

For a B220 canonical chart ciphertext g over qP, form W=t·g.
Represent its exact integer phase modulo qP as P J+η with the
original unwrapped chart error. Let r_i be the coefficientwise
centered representative of each W component's P limb. Define
`z=r₀+r₁ s=η+P K` over the integer negacyclic ring. First
restrict G to q with components `t⁻¹ (W_i−r_i)/P`.
The expected t-scaled phase is `J−K (mod q)`. Preserve the
original value ciphertext as its exact q limb. Pay one native
q product and relinearization. Grant a fresh canonical q
encryption of the selected `K[0]` only for the prepared
correspondence test. Compare the uncorrected early quotient, the
corrected low product, the fresh canonical q gain control with
the same realized q value, and the ordinary late B220 product on
the original QP value.

A B223-style protected r encrypts `(v+32) mod 64`.
Here v is the phase of the polynomial whose components are
the nearest 64-grid values of the corresponding centered P limbs.
Use `l=center_t(64⁻¹ mod t)`. Fuse the public term
`t⁻¹·l(v+32)` with the early restriction, then subtract
`l·rCT`. Require agreement with the unfused implementation and
with the same selected residue. Count the shared P-limb transforms
and grid extraction exactly once. This eliminates the separate
error-residue reconstruction and correction product in a late
weighted-correction backend. It leaves the protected lookup and its
keys as material costs.

Each released product is coefficient zero with a constant ideal
D and dense native value error. All other coefficients of K may
remain uncorrected. Check the full integer coefficient argument,
convolution, component quotient and post-relinearization observed
phase. A pre-centering argument outside q/2 is a rejection. Retain
both the B222 selected guard and any guard misses. The same shortcut
does not grant arbitrary packed coefficient releases with nonconstant
D. Benchmark outputs are diagnostic work and timing evidence only.

## Frozen Lean interfaces

Use `SparseReturnLowering.productCoeff` and its integer lowering law.
The first theorem `EarlyCarryQuotient.quotient_phase` assumes P>0,
odd P, actual input coefficient phase congruent to `P J+η` modulo
Pq, and centered remainder phase exactly `η+P K` at the selected
index. Prove that the ordinary centered quotient phase is congruent
to `J−K` modulo q at that index. The second theorem
`EarlyCarryQuotient.constant_weight_residue` works at index zero.
Given `t ∣ g[0]−j` and a constant plaintext value d with arbitrary
integer convolution error multiplied by t, prove
`t ∣ productCoeff(g,(d at 0)+t e,0)−j d`. The native output law
requires the chosen decoder argument to stay centered. Neither
statement supplies error size, negligible failure or cryptographic
security.

The basic operations use established RNS modulus-down and
coefficient multiplication. Chartier and Lemou's error
bootstrapping is the adjacent alternative for recovering the small
hidden integer. B225's test is the placement and amortization of
the carry correction at this particular weighted consumer.
[BGV homomorphic modulus management](https://eprint.iacr.org/2011/277) ·
[Exact Error Bootstrapping](https://opencryptology.org/2026/2630.pdf) ·
[B220 failure](220-protected-carrier.md) · [B222 carry and guard](222-carrier-carry.md)
