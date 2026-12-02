# Batch 021 frozen certified precision catalog statement

Frozen on 2026-12-02 against Mollu `6770a8a` and Lattigo v6.2.0.
This batch closes the empty certified precision catalog gap (`NUM-03` in `research/assumptions.json`) by connecting real/complex analytic EvalMod and per-stage CKKS operator error bounds directly to the integer catalog selector in `Mollu/Precision.lean`.

## Analytic error decomposition

Consider a CKKS refresh pipeline evaluated on an input vector whose slots satisfy `|m_i| ≤ ρ` with `0 ≤ ρ < 1/2` and integer modular wrap `k_i ∈ ℤ` with `|k_i| ≤ K` after ModRaise.
1. **Sine-to-identity truncation** (`sin_scaled_sub_self_le`): For every real `m` with `|m| ≤ ρ`,
   `|Real.sin (2 * π * m) / (2 * π) - m| ≤ (2 * π^2 / 3) * ρ^3`.
2. **EvalMod total certified error** (`evalMod_certified_error_le`): For any integer `k : ℤ`, real `m` with `|m| ≤ ρ`, approximating polynomial `P : ℝ → ℝ` with uniform error `|P (k + m) - Real.sin (2 * π * (k + m)) / (2 * π)| ≤ ε_poly`, and homomorphic evaluation noise `|evalP - P (k + m)| ≤ ε_eval`,
   `|evalP - m| ≤ (2 * π^2 / 3) * ρ^3 + ε_poly + ε_eval`.
   (Using exact periodicity `sin (2 * π * (k + m)) = sin (2 * π * m)` for `k : ℤ`.)
3. **Full refresh-plus-suffix composition** (`refresh_total_error_le`): Composing the certified EvalMod bound with linear transform row gains (`Mollu.RefreshModel.segmented_error_le`) and per-stage additive operator noise yields a single real worst-case bound `E_cert : ℝ` conditioned on the explicit noise-tail event `ℰ_δ`.
4. **Soundness bridge to `Mollu.Precision`** (`certified_fits_implies_real_bound` and `certified_select_sound`): Given a scale `U : ℕ` (`0 < U`, e.g. `10^12`), define a `CertifiedMode` pairing a `Mollu.Precision.Mode` with a proof that `E_cert * U ≤ (mode.localError : ℝ)`. Prove:
   - If `Mollu.Precision.Fits req cm.mode` holds (in `ℕ`) with `req.incoming` upper-bounding the real incoming error and `req.suffix` upper-bounding the suffix affine gain/local error, then the true real output error is `≤ (req.budget : ℝ) / U`.
   - Any mode returned by `Mollu.Precision.select req (catalog.map CertifiedMode.mode)` guarantees the real output error bound.
5. **Domain violation falsifier** (`domain_violation_half_witness`): At `m = 1/2` (wrapping boundary), `|Real.sin (2 * π * (1/2)) / (2 * π) - (1/2)| = 1/2`, strictly exceeding `(2 * π^2 / 3) * (1/8)^3` (and violating any tolerance `< 1/2`).

## Falsification and CPU experiment contract

- **Exact Python certifier** (`experiments/certified_precision.py`):
  Construct explicit non-empty certified modes for the pinned CKKS refresh profile (explicitly recording the sub-Gaussian tail parameter `τ` and union-bound failure probability `δ ≤ 2^{-40}` across `N` coefficients, plus conservative rational/float64 upper bounds on `(2π²/3) ρ³`, Chebyshev `ε_poly`, and canonical-norm key-switch/rescale bounds).
  Replay through `Mollu.Precision` (`experiments/PrecisionReplay.lean`) so the certified catalog is **non-empty** and strictly separates conditional-tail certified bounds from sampled heuristics.
- **Encrypted Lattigo residual validation** (`experiments/ckks/certified_precision_test.go`):
  Instrument actual Lattigo v6.2.0 bootstrapping per stage (ModRaise, CoeffsToSlots, EvalMod, SlotsToCoeffs) on encrypted vectors, verify that every empirical per-stage residual lies strictly inside its certified bound, report the exact conservatism (slack) ratio per stage, and demonstrate a deliberate domain-violation (`|m| = 0.5`) counterexample where the certificate refuses admission and actual error blows up.
