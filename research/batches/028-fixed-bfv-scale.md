# Batch 028 a fixed modular scale for fused parity reductions

Freeze the Batch 026 packed BFV schedule with the same primes,
`T=114689`, public inputs, and canonical masks. Change the
input scale from one to `S=−Q mod T` at the full prefix and
apply the same bias at scale S. Keep matrix weights and the
canonical row selector at scale one.

Lattigo's invariant product scale is `u*v*(−Q)⁻¹ mod T`.
Thus encrypting both rows at S makes their sum and product
share S at every reduction. The row mix can use one canonical
mask on the difference and add it to the sum. The value and
parity ciphertext layouts and all exact stage gates stay fixed.

Use three fresh draws. Report the modular scale, row-mask count,
first mismatch if present, and serialized key bytes. This branch
keeps all Q primes active and takes no timings. A decrease in
public mask operations is a structural result. Treat any actual
modulus drops and the centered-lift intervention as separate
experiments.
