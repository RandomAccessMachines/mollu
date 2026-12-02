# Batch 019 frozen conjugate-invariant real subring statement

Frozen on 2026-12-02 against Mollu `6770a8a` and Lattigo v6.2.0.
This batch investigates the fundamental real-subring track (`CI-CKKS`, Kim–Song ePrint 2018/952, Lattigo `ring.ConjugateInvariant` and `EvaluateConjugateInvariant`) as a direct structural alternative to the negacyclic one-branch projection obstructed in Batch 007 (`Mollu/BranchProjection.lean`).

## Algebraic model

Fix an even negacyclic degree `2 * h` with `0 < h` and a commutative ring `A`.
Represent `R = A[X] / (X^(2h) + 1)` by coefficient vectors `Fin (2 * h) → A` with negacyclic convolution `negMul`.
Define the conjugation involution `tau (f : Fin (2 * h) → A) : Fin (2 * h) → A` implementing `X ↦ X⁻¹ = -X^(2h-1)`:
- `tau f 0 = f 0`
- `tau f k = -f (2h - k)` for `1 ≤ k < 2h`.

A polynomial `f` is conjugate-invariant (`IsCI f`) iff `tau f = f`.
Let `mulXh f` denote multiplication by `X^h` in `R` (the algebraic square root of `-1` since `(X^h)^2 = X^(2h) = -1` and `tau (X^h) = -X^h`).

## Frozen theorem targets (`Mollu.ConjugateInvariant`)

1. `tau_involutive`: `tau (tau f) = f`.
2. `tau_add`: `tau (f + g) = tau f + tau g`.
3. `tau_mul`: `tau (negMul f g) = negMul (tau f) (tau g)`.
4. `isCI_mul`: `IsCI f → IsCI g → IsCI (negMul f g)` (exact subring closure).
5. `isCI_midpoint_zero`: If `∀ x : A, x + x = 0 → x = 0` and `IsCI f`, then `f ⟨h, _⟩ = 0` (exact half-dimension `h` subspace).
6. `galois_commutes_tau` and `isCI_galois`: For any odd `g : ℕ`, the negacyclic Galois automorphism `galois n g` commutes with `tau` and preserves `IsCI` — showing why CI-CKKS avoids the Batch 007 `flip_does_not_factor` rotation obstruction.
7. `packTwo_recover`: For `f g` satisfying `IsCI f` and `IsCI g`, setting `p = f + mulXh g` yields `p + tau p = f + f` and `-mulXh (p - tau p) = g + g` (the exact algebraic identity underlying Lattigo's two-real-to-one-complex packing in `EvaluateConjugateInvariant` and `DomainSwitcher`).
8. `imaginary_obstruction`: If `tau w = -w` and `w ≠ 0` (with `2` regular), then `¬ IsCI w` and `w + tau w = 0` (confirming CI-CKKS cannot carry an independent imaginary slot channel).

## Falsification and CPU experiment contract

- **Exact reference**: Lean executable witness (`experiments/ReferenceConjugateInvariant.lean`) + Python exact arithmetic over `Z / Q` (`experiments/conjugate_invariant.py`) checking all algebraic identities, Galois stability, and two-real-to-one-complex packing at `2h = 16`.
- **Encrypted Lattigo CPU comparison** (`experiments/ckks/ci_real_refresh_test.go`):
  Evaluate a matched real `affine -> square activation -> refresh -> affine` cut on identical real slot vectors comparing:
  1. Standard CKKS (`ring.Standard`, `LogN`, `S` real slots with 0 imaginary part);
  2. Conjugate-Invariant CKKS (`ring.ConjugateInvariant`, `LogN_CI = LogN - 1`, same `S` real slots!) with Lattigo `DomainSwitcher` (`RealToComplex` / `ComplexToReal`) wrapping a single ciphertext refresh;
  3. Amortized two-ciphertext CI refresh via Lattigo `EvaluateConjugateInvariant` packing two CI ciphertexts into one standard refresh.
- **Success / falsification gate**:
  Report exact real-slot max error, ciphertext bytes, evaluation-key bytes, consumed levels, and wall-clock work per real ciphertext. Explicitly check whether single-ciphertext `DomainSwitcher` conversion overhead erases CI's half-ring savings while two-ciphertext `EvaluateConjugateInvariant` amortizes refresh across two real ciphertexts.
