# Batch 204 · Frozen ordinary-product carry target

Freeze 2026-12-04 KST. Use the ingress and ordinary BGV product in
the B204 computation frozen at `9f6a9d4`. Let `u` be the integer
phase selected after the transparent ingress and let `q` be the
active ciphertext modulus. The first centered decode must remove
the integer quotient `m*j`, so its numerator is
`r = t*u - q*(m*j)`. The ordinary product by a scale-one value `d`
has centered numerator `r*d - q*k` for the second quotient `k`.

With `m*S + 1 = t` and the unit tag `s = −q*m` in `ZMod t`,
prove the following identity in `ZMod t`.

```text
s⁻¹ · ((t*u − q*(m*j))*d − q*k) = j*d − S*k
```

This is an equality of residues with the declared realized
centered numerators. The reference implementation must still
justify the two quotients and the pinned backend inputs separately.
The statement leaves machine-word representation, rounding and
key noise outside the proof. Exact finite witnesses determine
whether this carry changes the evaluated output. [B204 discriminator](204-aligned-odd-carrier-spec.md)
