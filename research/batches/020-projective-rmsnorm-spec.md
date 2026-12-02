# Batch 020 frozen projective numerator/denominator RMSNorm statement

Frozen on 2026-12-02 against Mollu `6770a8a` and Lattigo v6.2.0.
This batch tests the Numerator/Denominator discovery track from `research/agenda.md`: carrying an encrypted vector as a projective pair `(n, d)` with public lower bound `d ≥ d_min > 0` to eliminate an explicit reciprocal before RMSNorm.

## Distinguishing equation

For a vector `n : Fin h → ℝ` (`0 < h`), positive scalar denominator `d > 0`, and stabilization constant `ε > 0`:
```
rmsNorm (fun i => n i / d) ε i
  = (n i / d) / sqrt ((∑ j, (n j / d)^2) / h + ε)
  = n i / sqrt ((∑ j, (n j)^2) / h + ε * d^2)
  = projRmsNorm n d ε i
```

## Frozen theorem targets (`Mollu.ProjectiveRMSNorm`)

1. `rmsNorm_projective_cancel`: For `0 < h`, `0 < d`, `0 < ε`, and any `n : Fin h → ℝ`,
   `rmsNorm (fun i => n i / d) ε = projRmsNorm n d ε`.
2. `rmsNorm_negative_sign_obstruction`: If `d < 0`, `0 < h`, `0 < ε`, then
   `rmsNorm (fun i => n i / d) ε i = - projRmsNorm n d ε i`. Whenever `n i ≠ 0`, `projRmsNorm` produces the opposite sign, establishing that `d > 0` is strictly necessary.
3. `invSqrt_lipschitz`: For `0 < s_min`, `s_min ≤ a`, `s_min ≤ b`,
   `|(Real.sqrt a)⁻¹ - (Real.sqrt b)⁻¹| ≤ |a - b| / (2 * s_min * Real.sqrt s_min)`.
4. `projRmsNorm_perturbation_le`: Given public bounds `0 < d_min`, `d_min ≤ d`, `0 < ε`, `∀ i, |n i| ≤ B`, `∀ i, |δn i| ≤ η_n`, `|δd| ≤ η_d`, and `η_d < d_min`, letting `s_min = ε * (d_min - η_d)^2`, the perturbed projective RMSNorm satisfies an explicit closed-form worst-case uniform error bound in terms of `(B, d, ε, d_min, η_n, η_d)` — proving projective RMSNorm is conditionally Lipschitz without any `1/d` blowup when `d - η_d ≥ d_min - η_d > 0`.
5. `residual_denom_degree_growth`: Formalize a projective arithmetic expression AST (`var`, `scale`, `addSameDenom`, `addCrossDenom`) tracking denominator multiplicative depth and degree:
   - `scale` and `addSameDenom` preserve denominator degree (`deg = 1`, depth `+0`).
   - A balanced tree of depth `k` of cross-denominator additions produces denominator multiplicative depth `= k` and polynomial degree `= 2^k` (and a linear chain of `k` merges produces degree `k + 1` and depth `k`), describing these two representations of the residual expression.

## Falsification and CPU experiment contract

- **Exact Python reference** (`experiments/projective_rmsnorm.py`):
  Verify exact projective cancellation, negative-denominator sign flip, Lipschitz bound tightness on adversarial perturbations, and denominator magnitude/depth blowup across `k = 0..4` residual merges.
- **Encrypted Lattigo CKKS comparison** (`experiments/ckks/projective_rmsnorm_test.go`):
  On a single-head normalized cut (`x = n / d`, public `d ∈ [0.5, 2.0]`, `h = 8`, `ε = 0.05`):
  - Baseline: approximate `1/d` via polynomial/Newton iteration, multiply `n * inv(d)`, then approximate `invSqrt(mean(x^2) + ε)`.
  - Projective: form `mean(n^2) + ε * d^2` directly, then approximate `invSqrt` once and multiply by `n`.
  - Adversarial residual gate: add a second unrelated projective branch `(n_2, d_2)` via cross-multiplication `(d_2 n_1 + d_1 n_2, d_1 d_2)` before RMSNorm, and test a negative-denominator `d = -1.0` failure witness.
  Record consumed multiplicative levels, key switches, polynomial degree, and max absolute error against float64 RMSNorm.

## Evidence scope after Batch 023

The plaintext Chebyshev experiment searches selected degrees on a finite
grid and assigns modeled level counts. It supplies no uniform bound,
minimum degree across schedules, or executed Chebyshev circuit. The Go
case executes Newton arithmetic separately. [Correction and follow-up](../decisions/batch-023.md)
