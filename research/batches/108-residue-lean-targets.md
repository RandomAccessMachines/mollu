# Batch 108 frozen residue statements

Frozen on 2026-12-03 KST at `f587356` before Lean proof
development. Use `nearestWord (x, q) = (2x+q) div (2q)` on
signed integers. The lower half-step is included and the upper
half-step is excluded.

1. `polynomial_phase_no_widening`. Given integer representatives
   `left` and `right` agreeing coordinatewise modulo a divisor `d`,
   an integer-coefficient multivariate polynomial cannot produce two
   target residues modulo `M` disagreeing modulo `d` if `d` divides
   `M`. The two evaluations use the same public polynomial. This
   covers arithmetic in `Z/MZ` on the declared phase variables and
   excludes additional encrypted carry information or digit extraction.
2. `near_prime_rounding`. For `M > 0`, `M = t·unit`, `p = 1+t·λ`
   and `phase = unit·m + e + M·turn`, the nearest integer to
   `p·phase/M` is `λ·m + p·turn` when
   `−M ≤ 2(unit·m+p·e) < M`. All variables are signed integers.
3. `field_decode_preserved`. Let `Q > 0`, `target = λ·m + p·turn`,
   and let a transported phase at the native decode boundary have
   `−Q ≤ 2(p·phase−Q·target) < Q`. If `inv·(−Q·λ) ≡ 1 mod p`,
   then `inv·(p·phase−Q·nearestWord(p·phase,Q)) ≡ m mod p`.
   For odd `Q` the half-step tie cannot occur. This models the
   centered coefficient step and the public BGV scale inverse.

The first premise is tested using two reached addresses from the
same gap and unary inputs in the exact finite sweep. The second
is a pre-transport condition on each lookup sample. The third is
a post-transport condition covering proportional rounding, ring
switching, trace, and plaintext reinterpretation only through the
actual resulting phase. Neither rounding result supplies a
stage-independent bound on the induced BGV noise or permission to
multiply the returned ciphertext. A terminal field decode may pass
at a noise fraction that exceeds the next operation's budget.
[Finite width](107-modular-attention-width.md) · [Native boundary](108-torus-residue-bridge.md)
