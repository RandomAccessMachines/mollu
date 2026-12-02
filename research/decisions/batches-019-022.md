# Batches 019–022 constructions and decisions

This document records the four fundamental and foundational tracks executed after Batch 018 (`6770a8a`), incorporating all post-review remediations documented in [independent review](../reviews/batches-019-022-independent.md):

1. **Batch 019 (`FHE-018`) — Conjugate-Invariant Real Subring & Native Real Refresh (`CI-CKKS`)**
2. **Batch 020 (`FHE-019`) — Projective Numerator/Denominator RMSNorm**
3. **Batch 021 (`FHE-020`) — Conditional-Tail Certified Precision Bridge (`NUM-03` / `NUM-07`)**
4. **Batch 022 (`FHE-021`) — Joint Evaluation-Key Security Boundary & Concrete Lattice Audit (`SEC-08`)**

---

## Batch 019 (`FHE-018`): Conjugate-Invariant Real Subring (`CI-CKKS`)

- **Specification**: [019-conjugate-invariant-spec.md](../batches/019-conjugate-invariant-spec.md)
- **Lean module**: [Mollu/ConjugateInvariant.lean](../../Mollu/ConjugateInvariant.lean) · [Witness](../../experiments/ReferenceConjugateInvariant.lean)
- **Exact & encrypted evidence**: [conjugate_invariant.py](../../experiments/conjugate_invariant.py) · [batch-019-conjugate-invariant.json](../../benchmarks/batch-019-conjugate-invariant.json) · [ci_real_refresh_test.go](../../experiments/ckks/ci_real_refresh_test.go)

### Verified mathematics

Over any commutative ring `A` and negacyclic ring `R = A[X] / (X^n + 1)` with involution `tau : X ↦ X⁻¹ = -X^(n-1)`:
- `tau` is an involutive ring automorphism (`tau_involutive`, `tau_add`, `tau_mul`), so `R^+ = {f | tau f = f}` is a closed subring (`isCI_add`, `isCI_mul`).
- At even degree `n = 2h` with `2` regular, every `f ∈ R^+` has zero midpoint `f_h = 0` (`isCI_midpoint_zero`).
- Every odd-exponent monomial substitution `X ↦ X^g` commutes with `tau` and preserves `R^+` (`galois_commutes_tau`, `isCI_galois`, bijective whenever `Nat.Coprime g (2 * n)`, i.e. all odd `g` at power-of-two `n`) — contrasting directly with the Batch 007 negacyclic one-branch obstruction (`Mollu.BranchProjection.flip_does_not_factor`).
- Packing two real polynomials `f, g ∈ R^+` via `p = f + X^h g` recovers `p + tau p = f + f` and `-X^h(p - tau p) = g + g` (`packTwo_recover`), matching Lattigo's `EvaluateConjugateInvariant` / `BootstrapMany`.
- Any nonzero anti-symmetric imaginary component `w` (`tau w = -w`) is excluded from `R^+` and annihilated by `w + tau w = 0` (`imaginary_obstruction`).

### Encrypted Lattigo v6.2.0 CPU comparison (`LogN=11/10`, 64 real slots/vec, symmetric online timers excluding encode/encrypt/decrypt/decode)

| Arm | Ciphertext bytes | Key bytes | Max real error | Online time per real vector |
| --- | ---: | ---: | ---: | ---: |
| Arm 1: Standard separate (`ring.Standard`, 2 × 64-slot cts, 2 btp) | 131,438 | 145,309,845 | 9.55e-9 / 8.08e-9 | 136.80 ms |
| Arm 1b: Standard packed counter-baseline (1 × 128-slot ct, 1 btp) | 131,438 | 152,195,005 | 9.71e-9 / 8.00e-9 | 71.72 ms |
| Arm 2: CI single (`ring.ConjugateInvariant`, `LogN=10`, 1 ct) | 65,902 | 158,752,437 | 9.56e-9 | 139.59 ms |
| Arm 3: CI paired (`BootstrapMany`, 2 × 64-slot CI cts → 1 btp) | 65,902 | 158,752,437 | 9.71e-9 / 8.15e-9 | 70.55 ms |

### Decision

**Retain as a verified structural real-subring foundation; reject claims of unconditional single-ciphertext or sparse-slot refresh speedup.**
Single-ciphertext CI yields zero refresh speedup (`139.59 ms` vs `136.80 ms`) and costs `+9.25%` larger bootstrapping keys (`DomainSwitcher` introduces an `s_CI ↔ s_Std` KDM 2-cycle). On sparse real slots, packing two vectors into one Standard 128-slot ciphertext (`71.72 ms/vec`) matches CI paired `BootstrapMany` (`70.55 ms/vec`). At **equal RLWE security (fixed lattice dimension `N`)**, CI's true structural win is `2×` real slot capacity across nonlinear real arithmetic without complex-channel mixing.

---

## Batch 020 (`FHE-019`): Projective Numerator/Denominator RMSNorm

- **Specification**: [020-projective-rmsnorm-spec.md](../batches/020-projective-rmsnorm-spec.md)
- **Lean module**: [Mollu/ProjectiveRMSNorm.lean](../../Mollu/ProjectiveRMSNorm.lean) · [Witness](../../experiments/ReferenceProjectiveRMSNorm.lean)
- **Exact & encrypted evidence**: [projective_rmsnorm.py](../../experiments/projective_rmsnorm.py) · [batch-020-projective-rmsnorm.json](../../benchmarks/batch-020-projective-rmsnorm.json) · [projective_rmsnorm_test.go](../../experiments/ckks/projective_rmsnorm_test.go)

### Verified mathematics

- Exact projective cancellation (`rmsNorm_projective_cancel`): for `d > 0`, `ε > 0`, `rmsNorm(n / d, ε) = projRmsNorm(n, d, ε) = n / sqrt(mean(n²) + ε d²)`.
- Sign obstruction (`rmsNorm_negative_sign_obstruction`): for `d < 0`, `rmsNorm(n / d, ε) = -projRmsNorm(n, d, ε)`, proving positivity `d > 0` is strictly required.
- Public-parameter perturbation stability (`invSqrt_lipschitz`, `projRmsNorm_perturbation_le`): closed-form worst-case uniform perturbation bound depending strictly on public `(B, dMin, dMax, ε, ηn, ηd)` (exhibiting `1 / (dMin - ηd)³` sensitivity near zero).
- Residual/multi-head obstruction (`balancedCross_degree_and_depth`, `linearCross_degree_and_depth`): `k` levels of balanced cross-denominator additions force denominator degree `2^k` and depth `k` (linear chain: degree `k+1`, depth `k`).

### Worst-case Chebyshev BSGS counter-baseline (`|x_i| ≤ 1.0`, `ε = 0.05`, tol `1e-4`)

| Public `d` range | `d_max / d_min` | `S_proj` cond. number | Explicit Chebyshev total levels | Projective Chebyshev total levels | Net levels saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| `[0.75, 1.50]` | 2 | 84.0 | 12 | 9 | **3** |
| `[0.50, 2.00]` | 4 | 336.0 | 13 | 10 | **3** |
| `[0.25, 4.00]` | 16 | 5,376.0 | 14 | Infeasible (`deg > 127`) | **Regression** |

### Encrypted Lattigo v6.2.0 CKKS checks (`h=8`, `ε=0.05`)

- Midpoint `d = 1.25`: explicit Newton `1/d + RMSNorm` uses `21` levels (`err = 1.40e-6`); projective uses `14` levels (`err = 6.74e-6`).
- **Domain-extreme Newton falsifier (`d = 0.50, n ≈ 0.01`)**: same 4-iter `y0 = 1.5` schedule fails uniform convergence (`err = 2.53e-2`), confirming the 7-level Newton gap is a midpoint artifact.
- **Constructive residual merge (`d1 = 1.8, d2 = 1.9`)**: unretuned `y0 = 1.5` diverges catastrophically (`err = 7.78e+8`); retuned 5-iter `y0 = 0.6` costs `18` levels (`+4` over single-head, `err = 4.93e-6`).
- **Negative-`d` falsifier (`d = -1.25`)**: `err_vs_true = 2.548` vs `err_vs_negated = 6.74e-6`.

### Decision

**Retain narrowly for isolated single-head `d > 0` boundaries with tight `d_max/d_min ≤ 4` under Chebyshev BSGS (~3 levels saved); falsify unconditional savings for wide denominator ranges (`d_max/d_min ≥ 16`), fixed-Newton schedules, or cross-denominator residual merges.**

---

## Batch 021 (`FHE-020`): Conditional-Tail Precision Bridge (`NUM-03` / `NUM-07`)

- **Specification**: [021-certified-precision-spec.md](../batches/021-certified-precision-spec.md)
- **Lean module**: [Mollu/CertifiedPrecision.lean](../../Mollu/CertifiedPrecision.lean) · [Witness](../../experiments/ReferenceCertifiedPrecision.lean)
- **Exact & encrypted evidence**: [certified_precision.py](../../experiments/certified_precision.py) · [batch-021-certified-precision.json](../../benchmarks/batch-021-certified-precision.json) · [certified_precision_test.go](../../experiments/ckks/certified_precision_test.go)

### Verified mathematics

- Global cubic sine truncation (`abs_sin_sub_self_le`, `sin_scaled_sub_self_le`): `|sin(2πm)/(2π) - m| ≤ (2π²/3) ρ³`.
- Periodic EvalMod bound (`evalMod_certified_error_le`) composed directly with `Mollu.RefreshModel.segmented_error_le` (`refresh_total_error_le`) using true `ℓ_∞` row-sum operator norms (`rowBound`).
- Integer-catalog soundness (`certified_fits_implies_real_bound`, `certified_select_sound`): any mode selected by `Mollu.Precision.select` from a `CertifiedMode` list guarantees real post-suffix error `≤ budget / U`.
- Wrapping boundary falsifier (`domain_violation_half_witness`): at `m = 1/2`, exact error is `1/2`.

### Computed conditional-tail catalog & Lattigo validation (`max |m| = 1.0`, `ρ = 2⁻¹⁵`)

Using numerically computed CosDiscrete + double-angle polynomial errors with exact MVT + `h²/8` second-derivative cushions (`2001` pts/interval), true `ℓ_∞` DFT row-sum gains (`√S`), dense-key `H`, and shifted Hoeffding `K - 0.5 - ρ`:
- `conditional-logN11-K16-deg30` (`dense H=64`, `ℓ_∞ = 8`): computed `poly_err_norm = 1.91e-11`, total `E_cert = 5.839e-6` (`5,839,228` units), shifted Hoeffding `δ = 1.23e-3` (explicitly below the `2⁻⁴⁰` tail gate at `K=16`); empirical live Lattigo max error at full `max |m| = 1.0` is `1.729e-6` (**3.38× conservatism ratio**; stage levels `ModUp=18, CtS=14, EvalMod=6, StC=3, Bootstrap=3`).
- `conditional-logN15-K26-deg54` (`dense H=16384`, `ℓ_∞ = 11.31`, Lattigo-feasible `54 ≥ 2*(26-1)`): computed `poly_err_norm = 2.80e-12`, total `E_cert = 3.405e-5` (`34,048,460` units), shifted Hoeffding + 19-level union bound `δ = 6.87e-13 ≤ 2⁻⁴⁰`.
- **Rejected infeasible counterexample (`K=25, deg=30`)**: violates Lattigo's `Mod1Degree ≥ 2*(K-1)` check and suffers `> 1.38` message-unit approximation error.
- Lean `experiments/PrecisionReplay.lean` selects the conditional modes under budget `2e-4` and rejects them under `1e-7`. Wrapping falsifier (`m_norm = 0.5`) hits exact normalized error `0.5000`.

### Decision

**Retain as a verified conditional-tail analytic precision bridge (`NUM-07`); keep end-to-end Go-refined mode certification and `IND-CPA^D` smudging (`NUM-03`) explicitly open.**

---

## Batch 022 (`FHE-021`): Joint Evaluation-Key Security Boundary & Concrete Lattice Audit

- **Specification**: [022-key-graph-security-spec.md](../batches/022-key-graph-security-spec.md)
- **Lean module**: [Mollu/KeyGraphSecurity.lean](../../Mollu/KeyGraphSecurity.lean) · [Witness](../../experiments/ReferenceKeyGraphSecurity.lean)
- **Audit script & receipt**: [lattice_security_audit.py](../../experiments/lattice_security_audit.py) · [batch-022-lattice-security-audit.json](../../benchmarks/batch-022-lattice-security-audit.json)

### Verified mathematics

- Graph obstructions (`dirPath_rank_lt`, `cycle_forbids_topological_order`, `self_loop_forbids_topological_order`, `two_cycle_forbids_topological_order`) with concrete witnesses on Mollu's realized Batches 011–018 native one-56 graph (`838b` self-loop + `96b/838b` dense↔sparse 2-cycle: `mollu_refresh_graph_has_cycles`) vs. forward-only bridge (`forward_only_graph_acyclic`).
- Abstract helper lemmas: telescoping hybrid inequality (`acyclic_hybrid_peeling`), admissible-class postprocessing monotonicity (`postprocessing_advantage_le`), and multi-basis transcript dominance (`multi_basis_transcript_dominates`).

### Calibrated concrete lattice audit (primal uSVP + dual + weight-splitting MITM-hybrid + Odlyzko MITM; calibrated within `0.12–2.30` bits of Bossuat et al. 2024/463 Table 5.2 across `N = 4096..32768`)

| Realized Mollu profile | `N` | `log₂(QP)` | `H` | Raw BDGL16 bits | Bias-adjusted bits | Ordinary LWE verdict | KDM cycle? |
| --- | ---: | ---: | ---: | ---: | ---: | --- | :---: |
| `B002-refresh-two56-dense-H16384` | 32768 | 894.0 | 16384 | 126.21 | 123.91 | **Fails 128-bit** | Yes |
| `B002-refresh-two56-lattigo-H192` | 32768 | 894.0 | 192 | 114.43 | 112.13 | **Fails 128-bit** | Yes |
| `B004-refresh-two42-dense` | 32768 | 866.0 | 16384 | 130.59 | 128.29 | **Borderline (needs Sage MATZOV)** | Yes |
| `B011-018-native-one56-dense` | 32768 | 838.0 | 16384 | 135.26 | 132.96 | Clears 128-bit ordinary LWE | Yes |
| `B010-018-grouped-two35-mixed-dense` | 32768 | 852.0 | 16384 | 132.93 | 130.63 | Clears 128-bit ordinary LWE | Yes |
| `B011-p56-p28-dense` | 32768 | 866.0 | 16384 | 130.59 | 128.29 | **Borderline (needs Sage MATZOV)** | Yes |
| `B011-018-sparse-bridge-Q0P0` | 32768 | 96.0 | 32 | 130.74 | 128.44 | **Borderline (MITM-hybrid; needs Hou–Jiang)** | Yes |
| `COUNTEREXAMPLE-sparse-H32-at-full-QP` | 32768 | 838.0 | 32 | 68.54 | 66.24 | **Fails 128-bit (broken)** | Yes |
| `DEV-toy-LogN11-unit-test` | 2048 | 850.0 | 64 | 37.75 (`β=2`) | 37.75 | **Fails 128-bit (LLL-broken toy)** | Yes |
| `DEV-toy-LogN8-N256` | 256 | 200.0 | 32 | 28.75 (`β=2`) | 28.75 | **Fails 128-bit (LLL-broken toy)** | Yes |

### Decision

**Retain as Mollu's reproducible concrete security guardrail.**
Weight-splitting MITM-hybrid cuts the sparse `H=32, Q0*P0=96` bridge estimate down to `130.74` raw / `128.44` bias-adjusted bits—putting the sparse bridge, `B004 two-42`, and `B011 p56-p28` squarely in the **borderline** band that must be verified with external Sage `lattice-estimator` MATZOV dual-hybrid and Hou–Jiang (ePrint 2026/366) ring-aware hybrid decoding before any deployment claim. All refresh deployments (including Batch 019 CI-CKKS's `s_CI ↔ s_Std` 2-cycle) retain explicit circular/KDM obligations.
