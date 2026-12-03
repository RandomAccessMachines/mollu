# Batch 186 · Prime-aligned split-field phase character

Frozen 2026-12-03 KST at `1d27119` before implementation. Test
an exact prime-field analogue of SPRU on the B178 protected phase
boundary. Unlike the power-of-two address map screened in B184,
keep the actual low prime `q' = 2013265921`. Choose the first
prime `t'` at least `2^46` congruent to 1 modulo
`32768 q'`. Then the value ring of degree 16,384 splits over
`F_(t')` and the same field contains an element `ω` of exact
order `q'`. Reissue the independently encrypted F13 values
under the new value profile when pricing the construction.
[SPRU Sections 3–4](https://eprint.iacr.org/2025/651) ·
[Large-plaintext functional bootstrapping](https://opencryptology.org/2025/1717)

At lane `j`, include signs from sample extraction in the
public `a_(j,i)` and write the retained input phase as
`r_j = b_j + Σ_i a_(j,i) s_i mod q'`. Each of B178's 229
blocks contains three binary key coordinates with at most one
set bit. The block factor is

```text
1 + Σ_i (ω^(a_(j,i)) − 1) s_i .
```

All-zero blocks give 1 and the other cases select the
corresponding character. The product over blocks times
`ω^b_j` gives `ω^r_j`. No second rounding of each LWE
coordinate to a smaller power-of-two address is needed.
The rounding and noise already present in the B178 protected
phase still matter. Verify this identity and the declared
two-row SIMD reduction with independent small masks, at least
two factor ciphertext packs, and actual field arithmetic.
[B178 protected phase](178-module-sign-return.md)

Use the 264 B154 F40 words including the disjoint warmup to
fit one exact interpolation polynomial per head at the
nominal field characters. Use rounded F30 sigmoid target
codes enclosed by rational arithmetic. Compare the F30×F13
head fold with all 2,112 original B132 output features, with
no centered output overflow and `5e−4` output tolerance.
A clear test passes only at its stated phase coordinates.
Test the same polynomial at both adjacent phase cells
`r_j ± 1` under the earlier `2^-19`-turn uncertainty
contract and its sufficient `9e−5` gain tolerance. Reject
nominal-only interpolation if an adjacent cell fails.

In the declared native schedule use 256 independent lanes,
BGV's two 8,192-slot rows and 64 binary-selector blocks per
ciphertext. Pad 229 blocks to 256 and keep four packs, issued
as three ciphertexts of aligned secret bits per pack under
the independent value secret. Reduce each pack by five
cyclic column rotations and a row swap, then reduce the four
pack products by a balanced tree. Charge public masks,
relinearizations, the loaded selector ciphertexts, ordinary
one-P singleton rotation and relin banks, degree-based
readout and one wide value multiplication. Use one new
Q prime per multiplicative rescale for this price screen.
Grant omitted packing/key switching and nonlinearity accuracy
for a lower subtotal. Price against B168's fully paid
64,493,158-byte diagnostic projection. Sparse rekey exposure,
BGV depth and noise at the new plaintext prime, and matching
attack costs are separate gates. Intended decision is the
admission of the declared exact-field implementation, not
a lower bound on other packed field readouts or hybrid rows.

## Frozen stronger control · reciprocal character

After the one-way screen, also allow a second character
tree with negated public exponents, sharing the published
secret selectors and material identities. Use the same
centered F30 interpolation targets. Translate the consecutive
powers by half the nominal degree so the readout may use
both `ω^r` and `ω^(−r)`. Test both adjacent phase cells
again. Charge the earlier of each shared rotation key and
the common maximum relinearization capacity. Even if all
other costs are granted, the first rotation key and the
relinearization key are distinct published material in the
declared format. Preserve this result separately from the
one-way polynomial.
