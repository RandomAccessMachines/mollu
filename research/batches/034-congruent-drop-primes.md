# Batch 034 try standard tensoring with scale-preserving drop primes

Freeze the Batch 032 three-drop trace path, plaintext modulus
65537, ring degree, initial phase contract, Q0, P, and the three
38-bit limb budget. Replace the retired primes with the greatest
three primes below 2^38 that satisfy both NTT compatibility and
`q ≡ 2 mod T`. Use BGV tensoring in place of the invariant BFV
products and start with modular scale one. Keep the short centered
row selectors and the exact release contract.

A scale-one sum and BGV product both have scale one. The short
selector doubles the representation and its metadata scale.
The rescale divides the metadata by a prime equal to two modulo
T, returning to scale one. This tests whether avoiding the
invariant tensoring overhead is possible with the same limb
budget and exact output. These congruences do not control
ciphertext noise.

Use four fresh key draws and the same input fixtures. Select no
timing or security result from this batch. Only an exact path
may enter a future same-prime CPU comparison. If the exact
gate fails on this chain, record the earliest stage and
close this standard-tensor substitution.
