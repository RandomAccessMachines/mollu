# Independent Review and Cryptanalysis of Batches 019–022

This review records the original Batch 019–022 disposition. The
[Batch 023 correction](../decisions/batch-023.md) supersedes the affected
timing, precision, and security interpretations.

Reviewed against Mollu `6770a8a` + Batches 019–022 working changes using two separate
read-only review contexts (adversarial cryptanalysis under `fhe-cryptanalysis` and
independent mathematical/experimental review under `fhe-independent-review`).
All blocking and important findings from the initial pass were remediated and re-verified.

---

## Initial Blocking Findings & Post-Review Remediation

| ID | Finding (Initial Pass) | Remediation Applied & Verified |
| --- | --- | --- |
| `B-021-1` | `experiments/certified_precision.py` hardcoded `poly_approx_err = 1e-10` and included Lattigo-infeasible `K=25, deg=30` (true error `> 0.139`). | Replaced with numerical CosDiscrete + double-angle Chebyshev evaluation plus exact analytical MVT + `h²/8` second-derivative cushion (`2001` pts/interval). Enforced `Mod1Degree >= 2*(K-1)`, replaced `K=25, deg=30` with Lattigo-valid `K=26, deg=54` (`δ = 6.87e-13 ≤ 2⁻⁴⁰`), and recorded `K=25, deg=30` as an explicit rejected counterexample (`err > 1.38`). |
| `B-021-2` | `cts_row_gain = stc_row_gain = 1.0` violated `Mollu.RefreshModel.rowBound` (`ℓ_∞`), `stage_unit` used `ephemeral_H=32` instead of dense `H`, and Hoeffding omitted `0.5 + ρ` shift. | Updated to true `ℓ_∞` row sums (`√S = 8` / `11.31`), true dense `H` (`64` at `LogN=11`, `16384` at `LogN=15`) with gadget digit count `d_num = 8` and `2^r` EvalMod derivative amplification, and shifted Hoeffding `K - 0.5 - ρ`. Re-scoped as a **conditional-tail analytical precision bridge** (not end-to-end Go refinement or `IND-CPA^D`). |
| `B-021-3` | Frozen target `refresh_total_error_le` was missing from `Mollu/CertifiedPrecision.lean` (`import Mollu.RefreshModel` unused). | Proved `Mollu.CertifiedPrecision.refresh_total_error_le` directly composing `evalMod_certified_error_le` with `Mollu.RefreshModel.segmented_error_le`, with executable witness in `experiments/ReferenceCertifiedPrecision.lean`. |
| `B-020-1` | Batch 020's "7-level saving" was a single-midpoint (`d=1.25`) Newton artifact; fixed-4-iter Newton fails at domain extremes (`d=0.50` / `d=2.0`), and Chebyshev BSGS narrows the win. | Added worst-case Chebyshev BSGS counter-baseline in `experiments/projective_rmsnorm.py` across `d_max/d_min ∈ {2, 4, 16}` (showing **3 levels saved** on tight ratios `≤ 4` and **infeasibility at degree 127** for ratio `16`, cond `5376`) and added an encrypted Go domain-extreme Newton falsifier (`d=0.50, n~0.01`, `err = 2.53e-2`) in `projective_rmsnorm_test.go`. Replaced secret `d` with public `dMax` in Lean `projRmsNorm_perturbation_le`. |
| `B-022-1` | `lattice_security_audit.py` omitted dual attack & MITM-hybrid (overestimating sparse `H=32` by `> 50` bits), clamped toy rings at `lo=50`, skipped spec profiles (`B002 H=192`, `two-42`, `N=256`), and ignored `+2.30b` calibration bias at `N=32768`. | Added dual BKZ attack and full weight-splitting MITM-hybrid (`H=32, Q0*P0=96` drops from `193.72` to **`130.74` raw / `128.44` bias-adjusted — borderline**!), lowered `lo = 2` (toy rings report `beta = 2`), added all spec profiles, reconciled Lean `molluRefreshGraph` (`96`/`838` bits) with Batch 011, and parameterized `postprocessing_advantage_le` by an admissible adversary class. |
| `I-019-1` | Batch 019 Go test had asymmetric timer boundaries, lacked a packed Standard CKKS counter-baseline, and omitted CI's `s_CI ↔ s_Std` KDM 2-cycle. | Aligned symmetric online timers across all arms, added **Arm 1b (Standard 128-slot packed, 1 bootstrap)** showing `71.72 ms/vec` vs CI paired `70.55 ms/vec` (proving CI's true structural advantage at equal security is `2×` real-slot capacity during arithmetic, not sparse-slot refresh), and added `ci_ckks_domain_switcher` to Batch 022's KDM cycle audit. |

---

## Axiom Audit & Kernel Replay

- `lake env leanchecker -v Mollu` replayed all 31 modules with zero errors.
- `lake env lean tools/Audit.lean` verified that every theorem in `Mollu.ConjugateInvariant`, `Mollu.ProjectiveRMSNorm`, `Mollu.CertifiedPrecision`, and `Mollu.KeyGraphSecurity` depends strictly on a subset of `{propext, Classical.choice, Quot.sound}` (zero `sorry`, zero custom axioms).

---

## Separate Dispositions by Batch

### Batch 019 (`FHE-018` — Conjugate-Invariant Real Subring)
- **Algebra**: **ACCEPT** — Complete, non-trivial Lean proofs (`tau_involutive`, `tau_add`, `tau_mul`, `isCI_mul`, `isCI_midpoint_zero`, `galois_commutes_tau`, `isCI_galois`, `packTwo_recover`, `imaginary_obstruction`). `galois n g` is an endomorphism for odd `g` and an automorphism when `Nat.Coprime g (2 * n)` (all odd `g` for power-of-two `n`).
- **Error/Precision**: **QUALIFIED ACCEPT** — Matched `~9.6e-9` real-slot max error across all four arms on the `LogN=11/10` fixture; no worst-case error certificate for `DomainSwitcher`.
- **Security**: **SEPARATED / UNEQUAL RING IN TOY EXPERIMENT** — `LogN=10` CI vs `LogN=11` Standard holds slot count fixed, not RLWE dimension; equal-security deployment holds `N` fixed (yielding `2×` real slots per ciphertext) and introduces an `s_CI ↔ s_Std` KDM 2-cycle (`DomainSwitcher`).
- **Complexity/Performance**: **QUALIFIED (PARITY WITH PACKED STANDARD ON SPARSE SLOTS)** — Symmetric online timing shows single-ct CI (`139.59 ms`) has zero speedup over Standard (`136.80 ms`) while costing `+9.25%` key bytes; paired CI (`70.55 ms/vec`) matches Standard 128-slot packed (`71.72 ms/vec`) with `2×` smaller residual ciphertexts at half degree.
- **Novelty**: **KNOWN PRIOR ART (FORMALIZED)** — Kim–Song (ePrint 2018/952) and Lattigo v6.2.0; contribution is the Lean formalization contrasting directly with Batch 007 (`Mollu.BranchProjection`).
- **Practicality**: **CONDITIONAL** — Attractive for batched real-only workloads at equal `N` (2× real slot throughput across nonlinear arithmetic) when `+9.25%` domain-switching key storage is acceptable.

### Batch 020 (`FHE-019` — Projective Numerator/Denominator RMSNorm)
- **Algebra**: **ACCEPT** — Exact cancellation (`d > 0`), sign-flip obstruction (`d < 0`), public-parameter-only perturbation bound (`projRmsNorm_perturbation_le`), and syntactic residual-merge degree/depth recurrences are kernel-checked.
- **Error/Precision**: **QUALIFIED ACCEPT** — Perturbation bound is sound (exhibiting `1 / (dMin - ηd)^3` sensitivity near zero); Go experiment verifies `< 7e-6` at midpoint `d = 1.25` and explicitly falsifies uniform fixed-4-iter Newton convergence at domain extreme `d = 0.50` (`err = 2.53e-2`).
- **Security**: **OUT OF SCOPE / TOY** — Leveled `LogN=11` fixture; public `[d_min, d_max]` bounds must remain data-independent to prevent magnitude/divergence leakage.
- **Complexity/Performance**: **NARROWLY POSITIVE (FALSIFIED FOR WIDE RANGES)** — Against worst-case Chebyshev BSGS, projective cancellation saves **3 levels** for tight `d_max/d_min ∈ {2, 4}` (`12 → 9` and `13 → 10`), but becomes **infeasible (degree > 127)** at `d_max/d_min = 16` (`cond = 5376`) and degrades rapidly across cross-denominator residual merges (`+4` retuned levels after 1 merge).
- **Novelty**: **PROVISIONAL / INCREMENTAL** — Elementary projective identity paired with formal Lean perturbation/obstruction bounds and Chebyshev regime boundaries.
- **Practicality**: **NARROW** — Useful only at isolated single-head `d > 0` boundaries with tight `d_max/d_min ≤ 4`; rejected across residual merges or unnormalized wide-range denominators.

### Batch 021 (`FHE-020` — Conditional-Tail Certified Precision Bridge)
- **Algebra**: **ACCEPT** — Global cubic sine truncation (`abs_sin_sub_self_le`, `sin_scaled_sub_self_le`), periodic EvalMod bound (`evalMod_certified_error_le`), full segmented composition (`refresh_total_error_le`), wrapping falsifier (`domain_violation_half_witness`), and integer-catalog soundness (`certified_fits_implies_real_bound`, `certified_select_sound`) are kernel-checked.
- **Error/Precision**: **CONDITIONAL ACCEPT (`NUM-03` PARTIALLY CLOSED)** — Numerical CosDiscrete polynomial error + MVT `h²/8` cushion + true `ℓ_∞` DFT gains (`√S`) + dense-key `H` + shifted Hoeffding yield `5.839e-6` at `LogN=11` (`3.38×` conservatism over live Lattigo `1.729e-6` at `max |m| = 1.0`) and `3.405e-5` at `LogN=15, K=26, deg=54` (`δ = 6.87e-13 ≤ 2⁻⁴⁰`). End-to-end Go refinement and `IND-CPA^D` smudging remain explicitly open.
- **Security**: **SEPARATED** — Does not model Li–Micciancio approximate-decryption leakage.
- **Complexity/Performance**: **MODEL-ONLY COSTS** — Mode `medianNs` values are declared catalog weights; `PrecisionReplay.lean` selection agreement is verified.
- **Novelty**: **KNOWN ANALYSIS / NEW LEAN-TO-CATALOG BRIDGE** — Connects real analytic EvalMod + `RefreshModel` bounds directly to `Mollu.Precision.select`.
- **Practicality**: **HIGH** — Provides a non-vacuous (`3.38×` slack) conditional-tail error model and catches infeasible parameterizations (`K=25, deg=30`).

### Batch 022 (`FHE-021` — Joint Evaluation-Key Security Boundary & Concrete Lattice Audit)
- **Algebra**: **ACCEPT (SCOPED HONESTLY)** — Graph cycle obstructions (`cycle_forbids_topological_order`, `self_loop_forbids_topological_order`, `two_cycle_forbids_topological_order`, `mollu_refresh_graph_has_cycles`, `forward_only_graph_acyclic`) cleanly isolate the forward-only peeling boundary; `acyclic_hybrid_peeling`, `postprocessing_advantage_le` (parameterized by an admissible adversary class), and `multi_basis_transcript_dominates` are documented candidly as abstract inequality/quantifier/list lemmas.
- **Error/Precision**: **N/A**.
- **Security**: **ACCEPT AS INTERNAL SCREENING GUARDRAIL (SAGE DUAL-HYBRID STILL REQUIRED FOR BORDERLINE/SPARSE)** — Calibrated within `0.12–2.30` bits of Bossuat et al. (2024/463) Table 5.2; cleanly flags `B002` (`123.91` / `112.13` adj), full-QP sparse `H=32` (`66.24` adj), and toy rings (`beta = 2`) as failing 128-bit security, confirms `B011-018 native-one56` (`132.96` adj) and `grouped-two35` (`130.63` adj) clear 128-bit ordinary LWE, and honestly flags `B004 two-42` (`128.29` adj), `B011 p56-p28` (`128.29` adj), and `sparse Q0*P0=96` (`128.44` adj under MITM-hybrid!) as **borderline requiring external Sage MATZOV / Hou–Jiang 2026/366 verification**. All refresh profiles retain circular/KDM obligations.
- **Complexity/Performance**: **N/A** (offline audit `< 50 ms`).
- **Novelty**: **KNOWN PRIOR ART (AUDIT & GRAPH FORMALIZATION)**.
- **Practicality**: **HIGH** — Reproducible CI guardrail preventing under-secured parameter drift.
