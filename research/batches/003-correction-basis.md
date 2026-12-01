# Batch 003 correction basis

Frozen 2026-12-02 after the exact whole-space obstruction and the half-ring projection witness, before proof development. The earlier evidence suggests deferring and factoring the expensive interface while preserving the inexpensive state. It gives no basis for claiming that a public product stays compact.

## FHE-009 · Common quadratic-secret correction through a public basis

For quadratic coefficients `v` of degree-two ciphertexts under the same immutable key `s` and a public output map `W=A B` at one common modulus and scale, compute key-switch corrections for `B v`. Output `j` sums those corrections with weights from row `j` of `A` and keeps the already computed affine head for that output.

- `Mollu.CorrectionBasis.multiply_phase`. Degree-two convolution of two affine inputs over a commutative ring has phase exactly the product of their affine phases.
- `Mollu.CorrectionBasis.recompose_phase`. With correction `k` assumed to decrypt to `(B v)_k s²+ε_k` and arbitrary affine heads, the result has phase `phase(head_j)+(A B v)_j s²+(A ε)_j`.
- `Mollu.CorrectionBasis.width_lower_bound`. Over a field, if one fixed public factorization through a width-`r` space equals the intended `W` on every possible quadratic coefficient vector, `r≥rank(W)`. The claim concerns linear factorization of the correction and makes no bound on nonlinear or ciphertext-specific key-switch methods.

Use identical evaluation material and matched output level, scale and precision. Compare per-output lazy switching and an optimized baseline which factors all ciphertext components before switching. Include the cost of recombining the corrections. Leave key-dependent-message security and the cost of approximation outside the exact phase theorem.
