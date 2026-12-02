# Batches 019–022 constructions and decisions

These tracks follow Batch 018 (`6770a8a`). The
[Batch 023 corrections](batch-023.md) supersede the affected numerical,
timing, and security interpretations while preserving the original receipts.

1. **Batch 019 (`FHE-018`)** — Conjugate-invariant real subring and stock converted CKKS refresh.
2. **Batch 020 (`FHE-019`)** — Projective numerator/denominator RMSNorm.
3. **Batch 021 (`FHE-020`)** — Conditional analytic precision bridge.
4. **Batch 022 (`FHE-021`)** — Key-graph obstructions and ordinary-LWE screening.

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

### Exploratory Lattigo v6.2.0 CPU measurements

The CI arms use CI-to-Standard-to-CI refresh through the stock
`DomainSwitcher`. The fixed-order, single-shot runs use 64 real slots per
vector and `LogN=11/10`. The timer charges both affine transforms and their
public weight and bias encoding, activation, and refresh. It excludes input
encoding, encryption, decryption, and output decoding.

| Arm | Ciphertext bytes | Key bytes | Max real error | Online time per real vector |
| --- | ---: | ---: | ---: | ---: |
| Arm 1: Standard separate (`ring.Standard`, 2 × 64-slot cts, 2 btp) | 131,438 | 145,309,845 | 9.55e-9 / 8.08e-9 | 136.80 ms |
| Arm 1b: Standard packed counter-baseline (1 × 128-slot ct, 1 btp) | 131,438 | 152,195,005 | 9.71e-9 / 8.00e-9 | 71.72 ms |
| Arm 2: CI single (`ring.ConjugateInvariant`, `LogN=10`, 1 ct) | 65,902 | 158,752,437 | 9.56e-9 | 139.59 ms |
| Arm 3: CI paired (`BootstrapMany`, 2 × 64-slot CI cts → 1 btp) | 65,902 | 158,752,437 | 9.71e-9 / 8.15e-9 | 70.55 ms |

### Decision

Retain the exact subring and packing results and sampled real-slot
correctness. Timing observations remain exploratory. The CI keys include
both directions of the `DomainSwitcher` exposure. Ring dimension alone
does not establish comparable security. Native CI refresh remains open.

---

## Batch 020 (`FHE-019`): Projective Numerator/Denominator RMSNorm

- **Specification**: [020-projective-rmsnorm-spec.md](../batches/020-projective-rmsnorm-spec.md)
- **Lean module**: [Mollu/ProjectiveRMSNorm.lean](../../Mollu/ProjectiveRMSNorm.lean) · [Witness](../../experiments/ReferenceProjectiveRMSNorm.lean)
- **Exact & encrypted evidence**: [projective_rmsnorm.py](../../experiments/projective_rmsnorm.py) · [batch-020-projective-rmsnorm.json](../../benchmarks/batch-020-projective-rmsnorm.json) · [projective_rmsnorm_test.go](../../experiments/ckks/projective_rmsnorm_test.go)

### Verified mathematics

- Exact projective cancellation (`rmsNorm_projective_cancel`): for `d > 0`, `ε > 0`, `rmsNorm(n / d, ε) = projRmsNorm(n, d, ε) = n / sqrt(mean(n²) + ε d²)`.
- Sign obstruction (`rmsNorm_negative_sign_obstruction`): for `d < 0`, `rmsNorm(n / d, ε) = -projRmsNorm(n, d, ε)`, proving positivity `d > 0` is strictly required.
- Public-parameter perturbation stability (`invSqrt_lipschitz`, `projRmsNorm_perturbation_le`): closed-form worst-case uniform perturbation bound depending strictly on public `(B, dMin, dMax, ε, ηn, ηd)` (exhibiting `1 / (dMin - ηd)³` sensitivity near zero).
- The specified cross-denominator recurrences (`balancedCross_degree_and_depth`, `linearCross_degree_and_depth`) have denominator degree `2^k` for a balanced tree and `k+1` for a linear chain, both with depth `k`. The result concerns these expression trees.

### Sampled Chebyshev comparison and modeled depth

The search checks selected degrees on 4,097-point plaintext grids at
`|x_i| ≤ 1.0`, `ε = 0.05`, and tolerance `1e-4`. These are modeled level
counts. The experiment supplies neither a global minimum degree nor a
uniform error enclosure or executed CKKS Chebyshev schedule.
[Numerical replay](../../benchmarks/batch-020-projective-rmsnorm-regression.json)

| Public `d` range | `d_max / d_min` | `S_proj` cond. number | Explicit Chebyshev total levels | Projective Chebyshev total levels | Net levels saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| `[0.75, 1.50]` | 2 | 84.0 | 12 | 9 | **3** |
| `[0.50, 2.00]` | 4 | 336.0 | 13 | 10 | **3** |
| `[0.25, 4.00]` | 16 | 5,376.0 | 14 | No tested degree passed through 127 | **Regression** |

### Encrypted Lattigo v6.2.0 CKKS checks (`h=8`, `ε=0.05`)

- Midpoint `d = 1.25`: explicit Newton `1/d + RMSNorm` uses `21` levels (`err = 1.40e-6`); projective uses `14` levels (`err = 6.74e-6`).
- **Domain-extreme Newton falsifier (`d = 0.50, n ≈ 0.01`)**: same 4-iter `y0 = 1.5` schedule fails uniform convergence (`err = 2.53e-2`), confirming the 7-level Newton gap is a midpoint artifact.
- **Constructive residual merge (`d1 = 1.8, d2 = 1.9`)**: unretuned `y0 = 1.5` diverges catastrophically (`err = 7.78e+8`); retuned 5-iter `y0 = 0.6` costs `18` levels (`+4` over single-head, `err = 4.93e-6`).
- **Negative-`d` falsifier (`d = -1.25`)**: `err_vs_true = 2.548` vs `err_vs_negated = 6.74e-6`.

### Decision

Retain exact cancellation, the sign obstruction, the conditional
perturbation bound, and the measured Newton cases on their tested inputs.
For the residual fixture, Batch 023 replaces the untuned comparison with
a public-domain initializer and matched encrypted controls.
[Normalized RMSNorm](batch-023.md#normalized-projective-rmsnorm)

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

### Realized profile, scalar enclosure, and catalog

Lattigo explicitly uses `LogMessageRatio=8`. The observed ScaleDown scale
is `2^47` for the level-zero `2^40` input. The resulting scalar wrapped
radius for the model is approximately `1/256`. The archived `1/32768`
radius and the fitted surrogate polynomial cannot be used for this profile.

For the exported real CosDiscrete and double-angle recurrence with integer
wraps in `[-16,16]`, the exact/outward-rounded enclosure gives a
polynomial-versus-sine error at most `1509398590/10^12` in normalized
scalar coordinates. Error relative to the fractional coordinate is at
most `1509790772/10^12`. These bounds apply to ideal scalar arithmetic.
Stage replay reports sampled complex errors separately. The rebuilt
out-of-contract half fixture checks its actual internal coordinate before
interpreting the output. The earlier sine prediction remains an analytic
witness. [Realized profile](../../benchmarks/batch-021-realized-profile.json) ·
[Enclosure](../../benchmarks/batch-021-realized-precision.json) ·
[Stage samples](../../benchmarks/batch-021-realized-stages.json)

The legacy small mode's modeled per-refresh total failure probability,
`0.0012336232536552878`, exceeds `2^-40`. Compatibility, domain, output,
error, tail scope and evidence checks precede selection. Lean replays two
empty strict requests and one relaxed historical diagnostic request. The
operational certified catalog remains empty. `NUM-07` supplies
conditional composition and selection. `NUM-03` remains open.

---

## Batch 022 (`FHE-021`): Joint Evaluation-Key Security Boundary & Concrete Lattice Audit

- **Specification**: [022-key-graph-security-spec.md](../batches/022-key-graph-security-spec.md)
- **Lean module**: [Mollu/KeyGraphSecurity.lean](../../Mollu/KeyGraphSecurity.lean) · [Witness](../../experiments/ReferenceKeyGraphSecurity.lean)
- **Audit and receipts** — [Audit script](../../experiments/lattice_security_audit.py) · [Corrected screening](../../benchmarks/batch-022-lattice-security-corrected.json) · [External estimates](../../benchmarks/batch-022-external-sage.json)

### Verified mathematics

- Graph obstructions (`dirPath_rank_lt`, `cycle_forbids_topological_order`, `self_loop_forbids_topological_order`, `two_cycle_forbids_topological_order`) with concrete witnesses on Mollu's realized Batches 011–018 native one-56 graph (`838b` self-loop + `96b/838b` dense↔sparse 2-cycle: `mollu_refresh_graph_has_cycles`) vs. forward-only bridge (`forward_only_graph_acyclic`).
- Abstract helper lemmas: telescoping hybrid inequality (`acyclic_hybrid_peeling`), admissible-class postprocessing monotonicity (`postprocessing_advantage_le`), and multi-basis transcript dominance (`multi_basis_transcript_dominates`).

### Corrected exposure and screening

The historical two35 grouping and the realized asymmetric banks are
different exposures. The later dense target has `log₂(QP)=857.585230`
and local estimates of 132.05 raw and 129.75 adjusted bits, which put it
in the borderline band. The native and sparse low bridge have 132.96 and
128.44 adjusted bits respectively. The sparse primal and direct dual
searches have no feasible endpoint within the local search limit. The
modeled MITM-hybrid minimum for that profile is unchanged.

At degrees `4096,8192,16384,32768`, the published uniform-ternary
modulus ceilings are `106,214,430,868` bits. The local model gives offsets
of `+3.97,+2.93,+2.76,+2.30` bits relative to the target category label.
The existing N=32768 adjustment is unchanged. [Bossuat et al., Table 5.2](https://cic.iacr.org/p/1/4/26/pdf)

The pinned external ordinary-LWE run provides finite MATZOV primal results
for the two dense targets. The sparse target and dual cases remain
unresolved under its supported distribution and bounded run. The key-graph
lemmas establish obstructions to strict topological orders.
`acyclic_hybrid_peeling` is a telescoping inequality given assumed step
bounds. Joint multi-basis, circular and KDM security remains open.
[Corrected exposure review and reproduction](../reviews/batch-022-exposure-correction.md)
