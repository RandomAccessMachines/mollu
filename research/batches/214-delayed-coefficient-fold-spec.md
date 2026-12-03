# Batch 214 · Lower the weighted coefficient fold once

Freeze 2026-12-04 KST from `ff0f9b57a479f20fe8f7ad69085c89bfced906a8`. Test only the B211 delayed-final-lowering discriminator. Use the fixed `(259,421)` F13 value row, its nominal B201 high and fine gain codes centered in `t=40961,50177`, `q=87961108481` and the B168 odd `P=4503599627763713`. Treat `qP` as the ordered two-limb ciphertext modulus in the high evaluator. The output uses the canonical one-limb coefficient-domain BGV scale one. This is a weighted receiver prototype with prepared gain and value inputs. It has no encrypted nonlinear selector, earlier blind-rotation lowerings, full-slot conversion or benchmark claim.

## Exact before native

In `R=Z[X]/(X^512+1)`, write `J=Σ_h j_h X^h`, `D=Σ_{f,h} D_{f,h} X^(8f+7−h)` and put the F30 mean only at `X^(8f+7)`. Then the 64 coefficients `8f+7` of `JD+M` are exactly the eight-head fold for an actual query. Extra wrap from degree 512 through 518 enters positions zero through six and cannot enter any chosen coefficient. Test all 64 coefficients in both channels and fields against independent integer sums. Charge the native multiply for this fold. There is no automorphism in the coefficient layout.

Use high phases `P(t⁻¹J+E)+η_G`, `t⁻¹D+η_D` and `P t⁻¹M+η_M`, where `E` is an error already created before the delayed operation. The ordinary BGV tensor multiplies by `t` at scale one. Add the mean at `qP`. For centered remainders of the three degree-two components `C_i`, lower to the phase

```text
t⁻¹(JD+M) + Jη_D + D E + tEη_D
  + [η_G(D+tη_D)+η_M−(ρ₀+ρ₁s+ρ₂s²)]/P   (mod q).
```

The bracket is interpreted by integer divisibility of the full adjusted phase, with modular representatives tracked. The late local error is one coefficient error, while a prior `E` remains weighted. Use B211's actual two-unit corner at `t=50177`, and a synthetic quadratic remainder at selected coefficient seven that produces late error −2 from a case with exact prephase. Keep both effects distinct. A generic Q→QP lift of `V` can add `qk` to its physical phase and the cross term `tη_G qk`. Issue the native value directly in `qP`.

## Fixed native qualifier, conditional on exact gates

If the exact coefficient fold and the separated prior/local witness agree, execute one focused Go regression at `N=512`. Use Lattigo 6.2.0 native ordinary BGV tensor and explicit `BasisExtender.ModDownQPtoQNTT` on all three components. Encrypt raw coefficient polynomials over the two ciphertext limbs with fresh native symmetric randomness. Prepare the P-scaled signal before encryption so the high gain and mean ciphertext masks retain both limbs and their native errors are not scaled by P. Generate Hamming-weight-32 signed ternary keys, three fresh draws per field. Encode high and fine separately under the same key and reuse the actual F13 difference ciphertext across those two runs. Use the pinned native Gaussian error sampler and record its parameters. For each selected coefficient, require the native pre-lowering phase, centered component quotient and exact lowering residual to agree with a trusted integer reference. Require the final coefficient-domain decoded values to match all 64 intended residues in each field/channel/draw.

Lower at degree two, then pay for one relinearization with native Q-level key material using the same `P` as its auxiliary prime and the same realized secret polynomial. Check secret compatibility on both limbs. Record phase and decoding before and after relin, the added error and actual key bytes separately. No upper-basis relin, ciphertext transport, row-price savings or performance comparison is inferred from this one order. Preserve any first correctness failure and the fixed sample policy; continue exact diagnostics quietly without resampling a failed run. Only ordinary local compute leases. [B211 scalar envelope](211-factored-noise-maps.md) · [B204 value contract](204-aligned-odd-carrier.md) · [B168 paid comparison](168-shared-weighted.md)
