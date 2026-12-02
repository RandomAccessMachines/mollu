# Batch 021 frozen certified precision catalog statement

Frozen on 2026-12-02 against Mollu `6770a8a` and Lattigo v6.2.0.
The registered theorems connect a **real conditional** EvalMod model and
declared stage errors to the integer selector in `Mollu/Precision.lean`.
The backend obligation `NUM-03` and uniform complex accuracy stay open.
The remediation below supersedes the original experiment contract and
leaves the theorem statements and historical receipt intact.

## Analytic error decomposition

Consider the ideal real scalar coefficient coordinates supplied to EvalMod. The fractional coordinate satisfies `|m_i| ≤ ρ` with `0 ≤ ρ < 1/2`, and the integer modular wrap satisfies `k_i ∈ ℤ` with `|k_i| ≤ K`.
1. **Sine-to-identity truncation** (`sin_scaled_sub_self_le`): For every real `m` with `|m| ≤ ρ`,
   `|Real.sin (2 * π * m) / (2 * π) - m| ≤ (2 * π^2 / 3) * ρ^3`.
2. **EvalMod total certified error** (`evalMod_certified_error_le`): For any integer `k : ℤ`, real `m` with `|m| ≤ ρ`, approximating polynomial `P : ℝ → ℝ` with uniform error `|P (k + m) - Real.sin (2 * π * (k + m)) / (2 * π)| ≤ ε_poly`, and homomorphic evaluation noise `|evalP - P (k + m)| ≤ ε_eval`,
   `|evalP - m| ≤ (2 * π^2 / 3) * ρ^3 + ε_poly + ε_eval`.
   (Using exact periodicity `sin (2 * π * (k + m)) = sin (2 * π * m)` for `k : ℤ`.)
3. **Refresh-plus-suffix composition** (`refresh_total_error_le`): The abstract composition with linear row gains (`Mollu.RefreshModel.segmented_error_le`) and declared per-stage additive errors supplies a real bound when those hypotheses hold. A tail event and its probability require separate evidence.
4. **Soundness bridge to `Mollu.Precision`** (`certified_fits_implies_real_bound` and `certified_select_sound`): Given a scale `U : ℕ` (`0 < U`, e.g. `10^12`), define a `CertifiedMode` pairing a `Mollu.Precision.Mode` with a proof that `E_cert * U ≤ (mode.localError : ℝ)`. Prove:
   - If `Mollu.Precision.Fits req cm.mode` holds (in `ℕ`) with `req.incoming` upper-bounding the real incoming error and `req.suffix` upper-bounding the suffix affine gain/local error, then the true real output error is `≤ (req.budget : ℝ) / U`.
   - Any mode returned by `Mollu.Precision.select req (catalog.map CertifiedMode.mode)` guarantees the real output error bound.
5. **Domain violation falsifier** (`domain_violation_half_witness`): At `m = 1/2` (wrapping boundary), `|Real.sin (2 * π * (1/2)) / (2 * π) - (1/2)| = 1/2`, strictly exceeding `(2 * π^2 / 3) * (1/8)^3` (and violating any tolerance `< 1/2`).

## Remediated experiment contract

The historical NumPy fit remains archived as a surrogate model.
Its `2^-15` radius came from the input scale and misses the internal
message ratio `2^8`. Lattigo first applies ScaleDown and ModRaise.
CoeffsToSlots then supplies the normalized polynomial coordinate.
For the supported profile let `z` be its decoded real coefficient
slot and let `Δ_CtS` be its scale. The polynomial consumes
`z Δ_CtS / Δ_EvalMod - 1/(4 K)` as the Chebyshev variable.
The raw wrapped coordinate `x` is `K z Δ_CtS / Δ_EvalMod`.

For the ideal scalar lift the audited factors give
`x = f_wrap k + f_msg m` where `k` is the integer wrap and `m`
is a real coefficient in message units. Python authorizes an ideal
domain `|x-k| ≤ |f_msg| M + K |f_wrap - 1|` when `|m| ≤ M`
and `|k| ≤ K`. The factors derive from the realized integer
ModRaise multiplier, exact Q0, observed ScaleDown scale, CtS
multiplier and EvalMod scale. This enclosure starts from the ideal
lift and excludes operator noise.

Given the actual rational coefficient exports and rounded constants
`c_i`, the scalar program is Chebyshev evaluation followed by
`y ← 2 y² - c_i` and comparison in units divided by `QDiff`.
An outward dyadic grid bounds its difference from
`sin(2πx)/(2π)`. Machin's identity and alternating remainders
enclose π and the bounded Taylor remainder encloses the sine.
For each grid cell, the interpolation cushion is
`h² sup|e''| / 8`. Derivative bounds use the Chebyshev
derivative coefficients, including possible evaluation outside
`[-1, 1]`, and the exact derivatives of the double-angle steps.
Between-node amplitude bounds come from the grid plus
`h sup|y'| / 2`. The final integer budget conversion rounds
outward by exact rational ceiling. This establishes only an ideal
real-polynomial error premise on the stated normalized union.
For the realized profile with `K = 16`, the ideal scalar radius is approximately
`0.00390625`. The polynomial-to-sine error is bounded by `1,509,398,590`
units of `10^-12`. A grid witness at `x = -16 + ρ` already incurs
more than `0.001507` error in this scalar model.
[Exact Python](../../experiments/certified_precision.py) · [Enclosure receipt](../../benchmarks/batch-021-realized-precision.json)

The Go experiment checks realized scales and sampled complex stage
residuals. A wrapping test can instantiate the Lean half-witness
only if its observed internal coordinate is near the wrapping
boundary. The old input-scaling construction missed that coordinate.
In the archived run the corrected input landed within `1.2e-14`
of `-2.5` and exceeded the admitted input amplitude. The former
fixture landed within `1.7e-14` of `2`. The largest complex
error across the three within-domain fixtures was approximately `7.94e-5`.
Sampled residuals test backend correspondence at the sampled
inputs. Uniform error, the domain of the actual random
coefficients, and failure laws for CKKS primitives remain open.
[Go diagnostic](../../experiments/ckks/certified_precision_test.go) · [Stage receipt](../../benchmarks/batch-021-realized-stages.json)

Admission precedes cost optimization and requires the requested
geometry, domain, output level and scale, error, failure probability
and evidence class. The archived `0.0012336` is a numerical estimate
for one *modeled* refresh under shifted-wrap assumptions and 19
assumed per-level noise events. The historical sum invokes a union
bound, with no independence assumption across events. Its premises
have not been established for the backend. Its numerical value
exceeds `2^-40`; the corresponding diagnostic mode is rejected
at that budget even if the request allows archival model evidence.
The strict certified backend catalog remains empty.

The archived enclosures replay using separate pinned profile digests and
exact comparison. The Linux AMD64 export has different initial and
double-angle constants and dependent polynomial coefficients. Both
enclosures give the same ceiling in normalized scalar units and the
same admission decisions. [Linux AMD64 enclosure](../../benchmarks/batch-021-realized-precision-linux-amd64.json)

To analyze an independently exported Go profile at a separate path, supply
`--manifest PATH --expect-profile-digest SHA256` with the digest from that
fresh execution. The analysis checks the profile's current Go source hashes
and arithmetic preconditions before producing new evidence.
