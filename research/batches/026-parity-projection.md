# Batch 026 packed parity for exact projection requantization

**Frozen 2026-12-02 from `382be62`.** Test one signed layer
`y=floor(Σ_i w_i x_i / 2)` with eight signed-int8 features and
public signed-int4 weights. Include both byte extrema, zeros,
both weight parities and all-negative and all-positive dot products.
Pack 512 independent inputs with index `512*i+j`, so rotations
of 512, 1024 and 2048 aggregate each feature column. Return the
same 512 signed outputs in every feature plane. The output bound
is 4096 in magnitude.

Both schemes receive each value and the tag `s_i=(-1)^x_i`
encrypted with fresh randomness. Weights act on the value by
multiplication and on the tag by either selecting it or returning
one. Reduce with `(a,s)⋆(b,t)=(a+b,st)`. Recombine the aggregate
with `4*floor(z/2)=2z-1+tag`. Prove this identity and the
multiplicative parity addition law over signed integers. In BGV,
the final division is a public adjustment to the modular scale
by a unit. In CKKS use the corresponding numerical scale
interpretation, then check rounding of the released output.
Also freeze the weight-selection lemma: the parity of `w*x` is
one for even `w`, and the parity of `x` otherwise. The field
reconstruction statement assumes `4 ≠ 0` in the field and
expresses the integer identity after casting. Signed decoding uses
the separate centered-range assumption.

Use the exact RNS chain and distributions from Batch 025 and
`T=114689` in BGV. Compare BGV with two ciphertexts, BGV with
value and parity in opposite rows, and CKKS with separate
encrypted value and parity. In the packed BGV reduction, use
the rotated ciphertext in both a sum and a product. Select
the value row of the sum and the parity row of the product with
public masks. Charge that selection, any scale matching and the
final row exchange. Keep the strongest exact-integer and CKKS
comparators feasible over the full declared signed range.
Require exact BGV lanes and absolute real or complex error below
`0.25` in CKKS before reporting resource counts. Inspect keys,
actual product and rotation levels, and number of ciphertexts
at both input and output. Do not infer equal security or a timing
benefit from equal Q/P or fewer calls.

The first requantization spends the tag bit. From even byte
inputs, `x=2y` with `-64≤y≤63`, the initial tag is constant.
One additional floor then has a nonzero 127th finite difference,
so the single-word arithmetic continuation on that restriction
requires degree at least 127. A fourth-root tag supplies a
second bit at additional arithmetic cost. Check its exact
recurrence separately before committing to a second encrypted
layer. The present comparison supplies feasibility and operation
counts. Follow with a reserved paired timing experiment only for
surviving layouts.

The nearest alternatives include explicit conversions between
modular words and bits, programmable refresh, and public
quantized linear layers. The narrow question is whether this
particular packed reduction is cheaper after accounting for the
extra encoded information and the two realistic ciphertext
comparators. [Modular/bit bridging](https://arxiv.org/abs/2204.12201) ·
[Functional bootstrapping](https://eprint.iacr.org/2021/1135)
