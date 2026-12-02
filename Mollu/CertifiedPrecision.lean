import Mollu.Precision
import Mollu.RefreshModel
import Mathlib.Analysis.SpecialFunctions.Trigonometric.Bounds
import Mathlib.Analysis.SpecialFunctions.Trigonometric.Deriv
import Mathlib.Analysis.Calculus.MeanValue
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity

namespace Mollu.CertifiedPrecision

open scoped BigOperators Matrix

section EvalModBounds

private lemma one_sub_sq_div_two_le_cos {x : ℝ} (hx : 0 ≤ x) :
    1 - x ^ 2 / 2 ≤ Real.cos x := by
  let g : ℝ → ℝ := fun t => Real.cos t - 1 + t ^ 2 / 2
  have hderiv : ∀ t ∈ Set.Ici (0 : ℝ), HasDerivAt g (-Real.sin t + t) t := by
    intro t _
    have h1 : HasDerivAt Real.cos (-Real.sin t) t := Real.hasDerivAt_cos t
    have h2 : HasDerivAt (fun s : ℝ => (1 : ℝ)) 0 t := hasDerivAt_const t 1
    have h3 : HasDerivAt (fun s : ℝ => s ^ 2 / 2) t t := by
      have hp := hasDerivAt_pow 2 t
      have := hp.div_const 2
      convert this using 1
      ring
    simpa [g] using (h1.sub h2).add h3
  have hmono : MonotoneOn g (Set.Ici 0) := by
    apply monotoneOn_of_deriv_nonneg (convex_Ici 0)
    · exact fun t ht => (hderiv t ht).continuousAt.continuousWithinAt
    · exact fun t ht => (hderiv t (interior_subset ht)).differentiableAt.differentiableWithinAt
    · intro t ht
      have ht0 : 0 ≤ t := interior_subset ht
      rw [(hderiv t ht0).deriv]
      linarith [Real.sin_le ht0]
  have hge : g 0 ≤ g x := hmono (Set.self_mem_Ici) hx hx
  dsimp [g] at hge
  rw [Real.cos_zero] at hge
  linarith

private lemma sub_cube_div_six_le_sin {x : ℝ} (hx : 0 ≤ x) :
    x - x ^ 3 / 6 ≤ Real.sin x := by
  let f : ℝ → ℝ := fun t => Real.sin t - t + t ^ 3 / 6
  have hderiv : ∀ t ∈ Set.Ici (0 : ℝ), HasDerivAt f (Real.cos t - 1 + t ^ 2 / 2) t := by
    intro t _
    have h1 : HasDerivAt Real.sin (Real.cos t) t := Real.hasDerivAt_sin t
    have h2 : HasDerivAt (fun s : ℝ => s) 1 t := hasDerivAt_id t
    have h3 : HasDerivAt (fun s : ℝ => s ^ 3 / 6) (t ^ 2 / 2) t := by
      have hp := hasDerivAt_pow 3 t
      have := hp.div_const 6
      convert this using 1
      ring
    simpa [f] using (h1.sub h2).add h3
  have hmono : MonotoneOn f (Set.Ici 0) := by
    apply monotoneOn_of_deriv_nonneg (convex_Ici 0)
    · exact fun t ht => (hderiv t ht).continuousAt.continuousWithinAt
    · exact fun t ht => (hderiv t (interior_subset ht)).differentiableAt.differentiableWithinAt
    · intro t ht
      have ht0 : 0 ≤ t := interior_subset ht
      rw [(hderiv t ht0).deriv]
      linarith [one_sub_sq_div_two_le_cos ht0]
  have hge : f 0 ≤ f x := hmono (Set.self_mem_Ici) hx hx
  dsimp [f] at hge
  rw [Real.sin_zero] at hge
  linarith

/-- Global cubic sine-truncation error bound: `|sin x - x| ≤ |x|^3 / 6` for all `x : ℝ`. -/
theorem abs_sin_sub_self_le (x : ℝ) :
    |Real.sin x - x| ≤ |x| ^ 3 / 6 := by
  by_cases hx : 0 ≤ x
  · rw [abs_of_nonneg hx, abs_le]
    have h1 := Real.sin_le hx
    have h2 := sub_cube_div_six_le_sin hx
    have h3 : 0 ≤ x ^ 3 / 6 := by positivity
    constructor <;> linarith
  · have hx' : x < 0 := lt_of_not_ge hx
    have hneg : 0 ≤ -x := by linarith
    rw [abs_of_neg hx', abs_le]
    have h1 := Real.sin_le hneg
    have h2 := sub_cube_div_six_le_sin hneg
    rw [Real.sin_neg] at h1 h2
    have h3 : 0 ≤ (-x) ^ 3 / 6 := by positivity
    constructor <;> linarith

/-- Scaled sine approximation error for EvalMod:
    `|sin(2π m) / (2π) - m| ≤ (2 π^2 / 3) * ρ^3` whenever `|m| ≤ ρ`. -/
theorem sin_scaled_sub_self_le {m ρ : ℝ} (hm : |m| ≤ ρ) :
    |Real.sin (2 * Real.pi * m) / (2 * Real.pi) - m| ≤ (2 * Real.pi ^ 2 / 3) * ρ ^ 3 := by
  have h2pi : 0 < 2 * Real.pi := by positivity
  have hrew : Real.sin (2 * Real.pi * m) / (2 * Real.pi) - m =
      (Real.sin (2 * Real.pi * m) - 2 * Real.pi * m) / (2 * Real.pi) := by
    field_simp [ne_of_gt h2pi]
  rw [hrew, abs_div, abs_of_pos h2pi]
  have hcub := abs_sin_sub_self_le (2 * Real.pi * m)
  have hmul : |2 * Real.pi * m| = 2 * Real.pi * |m| := by
    rw [abs_mul, abs_of_pos h2pi]
  rw [hmul] at hcub
  have hρ : 0 ≤ ρ := le_trans (abs_nonneg m) hm
  have hpow : |m| ^ 3 ≤ ρ ^ 3 := pow_le_pow_left₀ (abs_nonneg m) hm 3
  have hstep : |Real.sin (2 * Real.pi * m) - 2 * Real.pi * m| / (2 * Real.pi) ≤
      ((2 * Real.pi * |m|) ^ 3 / 6) / (2 * Real.pi) :=
    div_le_div_of_nonneg_right hcub (le_of_lt h2pi)
  have halg : ((2 * Real.pi * |m|) ^ 3 / 6) / (2 * Real.pi) = (2 * Real.pi ^ 2 / 3) * |m| ^ 3 := by
    field_simp [ne_of_gt h2pi]
    ring
  rw [halg] at hstep
  have hcoef : 0 ≤ 2 * Real.pi ^ 2 / 3 := by positivity
  exact hstep.trans (mul_le_mul_of_nonneg_left hpow hcoef)

/-- Total certified EvalMod error on a modular-wrapped slot `k + m` (`k : ℤ`, `|m| ≤ ρ`),
    combining exact `2π`-periodicity, sine truncation, uniform polynomial error `εPoly`,
    and homomorphic evaluation error `εEval`. -/
theorem evalMod_certified_error_le (k : ℤ) (m ρ εPoly εEval evalP : ℝ)
    (P : ℝ → ℝ)
    (hm : |m| ≤ ρ)
    (hpoly : |P ((k : ℝ) + m) - Real.sin (2 * Real.pi * ((k : ℝ) + m)) / (2 * Real.pi)| ≤ εPoly)
    (heval : |evalP - P ((k : ℝ) + m)| ≤ εEval) :
    |evalP - m| ≤ (2 * Real.pi ^ 2 / 3) * ρ ^ 3 + εPoly + εEval := by
  have hper : Real.sin (2 * Real.pi * ((k : ℝ) + m)) = Real.sin (2 * Real.pi * m) := by
    have harg : 2 * Real.pi * ((k : ℝ) + m) = 2 * Real.pi * m + (k : ℝ) * (2 * Real.pi) := by ring
    rw [harg, Real.sin_add_int_mul_two_pi]
  rw [hper] at hpoly
  have hsin := sin_scaled_sub_self_le hm
  have hsplit : evalP - m =
      (evalP - P ((k : ℝ) + m)) +
      (P ((k : ℝ) + m) - Real.sin (2 * Real.pi * m) / (2 * Real.pi)) +
      (Real.sin (2 * Real.pi * m) / (2 * Real.pi) - m) := by ring
  rw [hsplit]
  have h1 := abs_add_le (evalP - P ((k : ℝ) + m))
    (P ((k : ℝ) + m) - Real.sin (2 * Real.pi * m) / (2 * Real.pi))
  have h2 := abs_add_le
    ((evalP - P ((k : ℝ) + m)) +
      (P ((k : ℝ) + m) - Real.sin (2 * Real.pi * m) / (2 * Real.pi)))
    (Real.sin (2 * Real.pi * m) / (2 * Real.pi) - m)
  linarith

/-- Wrapping boundary falsifier: at `m = 1/2`, sine-scaled EvalMod fails with exact error `1/2`. -/
theorem domain_violation_half_witness :
    |Real.sin (2 * Real.pi * (1 / 2 : ℝ)) / (2 * Real.pi) - (1 / 2 : ℝ)| = 1 / 2 := by
  have harg : 2 * Real.pi * (1 / 2 : ℝ) = Real.pi := by ring
  rw [harg, Real.sin_pi]
  norm_num

/-- End-to-end refresh composition (`refresh_total_error_le`):
    composes the certified EvalMod bound (`evalMod_certified_error_le`) directly with
    linear post-EvalMod stages (`Mollu.RefreshModel.segmented_error_le`, e.g., StC and
    linear projection) using explicit `ℓ_∞` row-sum bounds (`Mollu.RefreshModel.rowBound`). -/
theorem refresh_total_error_le {I : Type*} [Fintype I] [DecidableEq I]
    (stages : List (Mollu.RefreshModel.Segment I ℝ))
    (k : I → ℤ) (m : I → ℝ) (P : ℝ → ℝ)
    (evalError : I → ℝ) (ρ εPoly εEval : ℝ)
    (hm : ∀ j, |m j| ≤ ρ)
    (hpoly : ∀ j, |P ((k j : ℝ) + m j) -
        Real.sin (2 * Real.pi * ((k j : ℝ) + m j)) / (2 * Real.pi)| ≤ εPoly)
    (heval : ∀ j, |evalError j| ≤ εEval)
    (hstages : ∀ s ∈ stages, ∀ j, ‖s.error j‖ ≤ s.bound j)
    (i : I) :
    let poly : I → ℝ := fun j => P ((k j : ℝ) + m j)
    let slotBound : I → ℝ := fun _ => (2 * Real.pi ^ 2 / 3) * ρ ^ 3 + εPoly
    let evalBound : I → ℝ := fun _ => εEval
    ‖(Mollu.RefreshModel.run stages (poly + evalError) -
        Mollu.RefreshModel.suffix stages *ᵥ m) i‖ ≤
      Mollu.RefreshModel.rowBound (Mollu.RefreshModel.suffix stages) (slotBound + evalBound) i +
        (Mollu.RefreshModel.errorBounds stages).sum i := by
  dsimp only
  have hpoly_m : ∀ j : I, ‖P ((k j : ℝ) + m j) - m j‖ ≤ (2 * Real.pi ^ 2 / 3) * ρ ^ 3 + εPoly := by
    intro j
    rw [Real.norm_eq_abs]
    have h := evalMod_certified_error_le (k j) (m j) ρ εPoly 0 (P ((k j : ℝ) + m j)) P
      (hm j) (hpoly j) (by simp)
    linarith
  have heval_norm : ∀ j : I, ‖evalError j‖ ≤ εEval := fun j => by
    rw [Real.norm_eq_abs]; exact heval j
  exact Mollu.RefreshModel.segmented_error_le stages
    (fun j => P ((k j : ℝ) + m j)) m evalError
    (fun _ => (2 * Real.pi ^ 2 / 3) * ρ ^ 3 + εPoly) (fun _ => εEval)
    hpoly_m heval_norm hstages i

end EvalModBounds

section CatalogSoundness

/-- A certified refresh mode pairs a `Mollu.Precision.Mode` with a proof that its integer
    `localError` (at scale `U`) conservatively upper-bounds the real certified refresh error
    `realError` (under the mode's declared tail event and input domain). -/
structure CertifiedMode (U : ℕ) where
  mode : Mollu.Precision.Mode
  realError : ℝ
  realError_nonneg : 0 ≤ realError
  sound : realError * (U : ℝ) ≤ (mode.localError : ℝ)

/-- Soundness bridge: if an integer `Mollu.Precision.Request` admits a `CertifiedMode`
    at scale `U > 0`, and the actual real incoming error, suffix gain, and suffix local noise
    respect the integer request bounds, then the actual post-suffix real error is guaranteed
    to lie within `(req.budget : ℝ) / U`. -/
theorem certified_fits_implies_real_bound {U : ℕ} (hU : 0 < U)
    (req : Mollu.Precision.Request) (cm : CertifiedMode U)
    (hfits : Mollu.Precision.Fits req cm.mode)
    (realIncoming realSuffixGain realSuffixLocal realOutErr : ℝ)
    (hgain_nonneg : 0 ≤ realSuffixGain)
    (hin : realIncoming * (U : ℝ) ≤ (req.incoming : ℝ))
    (hgain : realSuffixGain ≤ (req.suffix.gain : ℝ))
    (hloc : realSuffixLocal * (U : ℝ) ≤ (req.suffix.localError : ℝ))
    (hprop : realOutErr ≤ realSuffixGain * (realIncoming + cm.realError) + realSuffixLocal) :
    realOutErr ≤ (req.budget : ℝ) / (U : ℝ) := by
  have hUpos : (0 : ℝ) < (U : ℝ) := Nat.cast_pos.mpr hU
  have hbudgetNat : req.suffix.gain * (req.incoming + cm.mode.localError) + req.suffix.localError ≤
      req.budget := hfits.2
  have hbudgetReal : (req.suffix.gain : ℝ) * ((req.incoming : ℝ) + (cm.mode.localError : ℝ)) +
      (req.suffix.localError : ℝ) ≤ (req.budget : ℝ) := by
    exact_mod_cast hbudgetNat
  have hsum : (realIncoming + cm.realError) * (U : ℝ) ≤
      (req.incoming : ℝ) + (cm.mode.localError : ℝ) := by
    have := cm.sound
    linarith
  have hsum_nonneg : 0 ≤ (req.incoming : ℝ) + (cm.mode.localError : ℝ) := by positivity
  have hmul : realSuffixGain * ((realIncoming + cm.realError) * (U : ℝ)) ≤
      (req.suffix.gain : ℝ) * ((req.incoming : ℝ) + (cm.mode.localError : ℝ)) := by
    by_cases hsign : 0 ≤ (realIncoming + cm.realError) * (U : ℝ)
    · exact mul_le_mul hgain hsum hsign (by positivity)
    · have hle0 : realSuffixGain * ((realIncoming + cm.realError) * (U : ℝ)) ≤ 0 :=
        mul_nonpos_of_nonneg_of_nonpos hgain_nonneg (le_of_not_ge hsign)
      have hge0 : 0 ≤ (req.suffix.gain : ℝ) * ((req.incoming : ℝ) + (cm.mode.localError : ℝ)) :=
        by positivity
      exact hle0.trans hge0
  rw [le_div_iff₀ hUpos]
  calc
    realOutErr * (U : ℝ)
        ≤ (realSuffixGain * (realIncoming + cm.realError) + realSuffixLocal) * (U : ℝ) :=
          mul_le_mul_of_nonneg_right hprop (le_of_lt hUpos)
    _ = realSuffixGain * ((realIncoming + cm.realError) * (U : ℝ)) + realSuffixLocal * (U : ℝ) := by
          ring
    _ ≤ (req.suffix.gain : ℝ) * ((req.incoming : ℝ) + (cm.mode.localError : ℝ)) +
          (req.suffix.localError : ℝ) := add_le_add hmul hloc
    _ ≤ (req.budget : ℝ) := hbudgetReal

/-- End-to-end certified catalog selection soundness: if `Mollu.Precision.select` returns
    `some m` from a certified catalog, there exists a matching `CertifiedMode` in the catalog
    whose real refresh error satisfies the post-suffix budget `(req.budget : ℝ) / U`. -/
theorem certified_select_sound {U : ℕ} (hU : 0 < U)
    (req : Mollu.Precision.Request) (catalog : List (CertifiedMode U))
    (m : Mollu.Precision.Mode)
    (hsel : Mollu.Precision.select req (catalog.map CertifiedMode.mode) = some m)
    (realIncoming realSuffixGain realSuffixLocal : ℝ)
    (hgain_nonneg : 0 ≤ realSuffixGain)
    (hin : realIncoming * (U : ℝ) ≤ (req.incoming : ℝ))
    (hgain : realSuffixGain ≤ (req.suffix.gain : ℝ))
    (hloc : realSuffixLocal * (U : ℝ) ≤ (req.suffix.localError : ℝ)) :
    ∃ cm ∈ catalog, cm.mode = m ∧
      req.depth ≤ cm.mode.restoredDepth ∧
      realSuffixGain * (realIncoming + cm.realError) + realSuffixLocal ≤
        (req.budget : ℝ) / (U : ℝ) := by
  have hcorr := Mollu.Precision.select_correct req (catalog.map CertifiedMode.mode)
  rw [hsel] at hcorr
  obtain ⟨hmem, hfits, _⟩ := hcorr
  rcases List.mem_map.mp hmem with ⟨cm, hcmMem, hcmEq⟩
  refine ⟨cm, hcmMem, hcmEq, ?_, ?_⟩
  · rw [hcmEq]; exact hfits.1
  · rw [← hcmEq] at hfits
    exact certified_fits_implies_real_bound hU req cm hfits
      realIncoming realSuffixGain realSuffixLocal _ hgain_nonneg hin hgain hloc le_rfl

end CatalogSoundness

end Mollu.CertifiedPrecision
