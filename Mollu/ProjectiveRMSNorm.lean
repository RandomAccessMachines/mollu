import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity

namespace Mollu.ProjectiveRMSNorm

open scoped BigOperators

section ExactAndPerturbation

/-- Standard RMSNorm on `Fin h → ℝ` with stabilization constant `ε`. -/
noncomputable def rmsNorm {h : ℕ} (x : Fin h → ℝ) (ε : ℝ) (i : Fin h) : ℝ :=
  x i / Real.sqrt ((∑ j : Fin h, (x j) ^ 2) / (h : ℝ) + ε)

/-- Projective RMSNorm on `(n, d)` computing `n / sqrt(mean(n^2) + ε d^2)`. -/
noncomputable def projDenomSq {h : ℕ} (n : Fin h → ℝ) (d ε : ℝ) : ℝ :=
  (∑ j : Fin h, (n j) ^ 2) / (h : ℝ) + ε * d ^ 2

noncomputable def projRmsNorm {h : ℕ} (n : Fin h → ℝ) (d ε : ℝ) (i : Fin h) : ℝ :=
  n i / Real.sqrt (projDenomSq n d ε)

private lemma mean_sq_div {h : ℕ} (n : Fin h → ℝ) (d : ℝ) :
    (∑ j : Fin h, (n j / d) ^ 2) / (h : ℝ) =
      ((∑ j : Fin h, (n j) ^ 2) / (h : ℝ)) / d ^ 2 := by
  have hsum : (∑ j : Fin h, (n j / d) ^ 2) = (∑ j : Fin h, (n j) ^ 2) / d ^ 2 := by
    simp_rw [div_pow, div_eq_mul_inv]
    rw [← Finset.sum_mul]
  rw [hsum, div_right_comm]

private lemma projDenomSq_pos {h : ℕ} (n : Fin h → ℝ) (d ε : ℝ)
    (hd : d ≠ 0) (hε : 0 < ε) : 0 < projDenomSq n d ε := by
  unfold projDenomSq
  have h1 : 0 ≤ (∑ j : Fin h, (n j) ^ 2) / (h : ℝ) := by positivity
  have h2 : 0 < ε * d ^ 2 := by positivity
  linarith

/-- For any positive scalar denominator `d > 0`, `rmsNorm (n / d) ε = projRmsNorm n d ε`. -/
theorem rmsNorm_projective_cancel {h : ℕ} (n : Fin h → ℝ) (d ε : ℝ)
    (hd : 0 < d) (hε : 0 < ε) :
    rmsNorm (fun i => n i / d) ε = projRmsNorm n d ε := by
  funext i
  unfold rmsNorm projRmsNorm
  have hdne : d ≠ 0 := ne_of_gt hd
  have hS : 0 < projDenomSq n d ε := projDenomSq_pos n d ε hdne hε
  have hinside : (∑ j : Fin h, (n j / d) ^ 2) / (h : ℝ) + ε =
      projDenomSq n d ε / d ^ 2 := by
    rw [mean_sq_div n d]
    unfold projDenomSq
    field_simp [hdne]
  rw [hinside, Real.sqrt_div (le_of_lt hS), Real.sqrt_sq (le_of_lt hd)]
  have hsqrt : Real.sqrt (projDenomSq n d ε) ≠ 0 := ne_of_gt (Real.sqrt_pos.mpr hS)
  field_simp [hdne, hsqrt]

/-- When `d < 0`, projective cancellation reverses the sign of RMSNorm. -/
theorem rmsNorm_negative_sign_obstruction {h : ℕ} (n : Fin h → ℝ) (d ε : ℝ)
    (hd : d < 0) (hε : 0 < ε) (i : Fin h) :
    rmsNorm (fun j => n j / d) ε i = -projRmsNorm n d ε i := by
  unfold rmsNorm projRmsNorm
  have hdne : d ≠ 0 := ne_of_lt hd
  have hS : 0 < projDenomSq n d ε := projDenomSq_pos n d ε hdne hε
  have hinside : (∑ j : Fin h, (n j / d) ^ 2) / (h : ℝ) + ε =
      projDenomSq n d ε / d ^ 2 := by
    rw [mean_sq_div n d]
    unfold projDenomSq
    field_simp [hdne]
  have hsq : Real.sqrt (d ^ 2) = -d := by
    rw [Real.sqrt_sq_eq_abs, abs_of_neg hd]
  rw [hinside, Real.sqrt_div (le_of_lt hS), hsq]
  have hsqrt : Real.sqrt (projDenomSq n d ε) ≠ 0 := ne_of_gt (Real.sqrt_pos.mpr hS)
  field_simp [hdne, hsqrt]

/-- Exact algebraic Lipschitz bound for `s ↦ 1 / sqrt s` on `[sMin, ∞)`. -/
theorem invSqrt_lipschitz {sMin a b : ℝ}
    (hs : 0 < sMin) (ha : sMin ≤ a) (hb : sMin ≤ b) :
    |(Real.sqrt a)⁻¹ - (Real.sqrt b)⁻¹| ≤ |a - b| / (2 * sMin * Real.sqrt sMin) := by
  have ha0 : 0 < a := lt_of_lt_of_le hs ha
  have hb0 : 0 < b := lt_of_lt_of_le hs hb
  have hsa : 0 < Real.sqrt a := Real.sqrt_pos.mpr ha0
  have hsb : 0 < Real.sqrt b := Real.sqrt_pos.mpr hb0
  have hss : 0 < Real.sqrt sMin := Real.sqrt_pos.mpr hs
  have hlea : Real.sqrt sMin ≤ Real.sqrt a := Real.sqrt_le_sqrt ha
  have hleb : Real.sqrt sMin ≤ Real.sqrt b := Real.sqrt_le_sqrt hb
  have hsum_pos : 0 < Real.sqrt a + Real.sqrt b := add_pos hsa hsb
  have hdiff_id : (Real.sqrt a)⁻¹ - (Real.sqrt b)⁻¹ =
      (b - a) / (Real.sqrt a * Real.sqrt b * (Real.sqrt a + Real.sqrt b)) := by
    have hsqa : Real.sqrt a * Real.sqrt a = a := Real.mul_self_sqrt (le_of_lt ha0)
    have hsqb : Real.sqrt b * Real.sqrt b = b := Real.mul_self_sqrt (le_of_lt hb0)
    have hne : Real.sqrt a * Real.sqrt b * (Real.sqrt a + Real.sqrt b) ≠ 0 := by positivity
    rw [inv_sub_inv (ne_of_gt hsa) (ne_of_gt hsb)]
    rw [div_eq_div_iff (mul_ne_zero (ne_of_gt hsa) (ne_of_gt hsb)) hne]
    calc
      (Real.sqrt b - Real.sqrt a) * (Real.sqrt a * Real.sqrt b * (Real.sqrt a + Real.sqrt b))
          = (Real.sqrt b * Real.sqrt b - Real.sqrt a * Real.sqrt a) * (Real.sqrt a * Real.sqrt b) := by
            ring
      _ = (b - a) * (Real.sqrt a * Real.sqrt b) := by rw [hsqa, hsqb]
  rw [hdiff_id, abs_div, abs_sub_comm]
  have hdenom_pos : 0 < Real.sqrt a * Real.sqrt b * (Real.sqrt a + Real.sqrt b) := by positivity
  rw [abs_of_pos hdenom_pos]
  have hdenom_lb : 2 * sMin * Real.sqrt sMin ≤
      Real.sqrt a * Real.sqrt b * (Real.sqrt a + Real.sqrt b) := by
    have hprod : sMin ≤ Real.sqrt a * Real.sqrt b := by
      calc
        sMin = Real.sqrt sMin * Real.sqrt sMin := (Real.mul_self_sqrt (le_of_lt hs)).symm
        _ ≤ Real.sqrt a * Real.sqrt b :=
          mul_le_mul hlea hleb (le_of_lt hss) (le_of_lt hsa)
    have hsum : 2 * Real.sqrt sMin ≤ Real.sqrt a + Real.sqrt b := by linarith
    have h1 := mul_le_mul hprod hsum (by positivity) (le_of_lt (mul_pos hsa hsb))
    linarith
  exact div_le_div_of_nonneg_left (abs_nonneg _) (by positivity) hdenom_lb

private lemma sq_perturbation_bound (x δ B η : ℝ)
    (hx : |x| ≤ B) (hδ : |δ| ≤ η) :
    |(x + δ) ^ 2 - x ^ 2| ≤ 2 * B * η + η ^ 2 := by
  have h1 : (x + δ) ^ 2 - x ^ 2 = 2 * x * δ + δ ^ 2 := by ring
  rw [h1]
  have hB : 0 ≤ B := le_trans (abs_nonneg x) hx
  have hη : 0 ≤ η := le_trans (abs_nonneg δ) hδ
  calc
    |2 * x * δ + δ ^ 2| ≤ |2 * x * δ| + |δ ^ 2| := abs_add_le _ _
    _ = 2 * |x| * |δ| + |δ| ^ 2 := by
      rw [abs_mul, abs_mul, abs_of_nonneg (by norm_num : (0 : ℝ) ≤ 2), abs_pow]
    _ ≤ 2 * B * η + η ^ 2 := by
      have h1 : |x| * |δ| ≤ B * η := mul_le_mul hx hδ (abs_nonneg _) hB
      have h2 : |δ| ^ 2 ≤ η ^ 2 := sq_le_sq.mpr (by rw [abs_abs, abs_of_nonneg hη]; exact hδ)
      linarith

private lemma mean_sq_perturbation_bound {h : ℕ} (hh : 0 < h)
    (n δn : Fin h → ℝ) (B ηn : ℝ)
    (hn : ∀ j, |n j| ≤ B) (hδn : ∀ j, |δn j| ≤ ηn) :
    |(∑ j : Fin h, (n j + δn j) ^ 2) / (h : ℝ) - (∑ j : Fin h, (n j) ^ 2) / (h : ℝ)| ≤
      2 * B * ηn + ηn ^ 2 := by
  have hhpos : (0 : ℝ) < (h : ℝ) := Nat.cast_pos.mpr hh
  rw [← sub_div, abs_div, abs_of_pos hhpos, ← Finset.sum_sub_distrib]
  have hsum : |∑ j : Fin h, ((n j + δn j) ^ 2 - (n j) ^ 2)| ≤
      (h : ℝ) * (2 * B * ηn + ηn ^ 2) := by
    calc
      |∑ j : Fin h, ((n j + δn j) ^ 2 - (n j) ^ 2)|
          ≤ ∑ j : Fin h, |(n j + δn j) ^ 2 - (n j) ^ 2| := Finset.abs_sum_le_sum_abs _ _
      _ ≤ ∑ _j : Fin h, (2 * B * ηn + ηn ^ 2) :=
        Finset.sum_le_sum fun j _ => sq_perturbation_bound (n j) (δn j) B ηn (hn j) (hδn j)
      _ = (h : ℝ) * (2 * B * ηn + ηn ^ 2) := by
        rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]
  rw [div_le_iff₀ hhpos]
  linarith

/-- Explicit worst-case perturbation bound for projective RMSNorm under public bounds
    `0 < dMin ≤ d ≤ dMax` and denominator perturbation `|δd| ≤ ηd < dMin`.
    The right-hand side depends strictly on public parameters `(B, dMin, dMax, ε, ηn, ηd)`
    (no secret `d`), while exhibiting the `1 / (dMin - ηd)^3` sensitivity near zero. -/
theorem projRmsNorm_perturbation_le {h : ℕ} (hh : 0 < h)
    (n δn : Fin h → ℝ) (d δd ε dMin dMax B ηn ηd : ℝ)
    (hε : 0 < ε) (hdMin : 0 < dMin) (hd : dMin ≤ d) (hdMax : d ≤ dMax)
    (hηd_nonneg : 0 ≤ ηd) (hηd_lt : ηd < dMin)
    (hn : ∀ j, |n j| ≤ B) (hδn : ∀ j, |δn j| ≤ ηn) (hδd : |δd| ≤ ηd)
    (i : Fin h) :
    let sMin := ε * (dMin - ηd) ^ 2
    let ΔS := (2 * B * ηn + ηn ^ 2) + ε * (2 * dMax * ηd + ηd ^ 2)
    |projRmsNorm (n + δn) (d + δd) ε i - projRmsNorm n d ε i| ≤
      ηn / Real.sqrt sMin + B * ΔS / (2 * sMin * Real.sqrt sMin) := by
  dsimp only
  set sMin := ε * (dMin - ηd) ^ 2
  set S := projDenomSq n d ε
  set S' := projDenomSq (n + δn) (d + δd) ε
  have hmargin : 0 < dMin - ηd := by linarith
  have hsMin_pos : 0 < sMin := by positivity
  have hS_ge : sMin ≤ S := by
    unfold S projDenomSq
    have hmean : 0 ≤ (∑ j : Fin h, (n j) ^ 2) / (h : ℝ) := by positivity
    have hsq : (dMin - ηd) ^ 2 ≤ d ^ 2 := by nlinarith
    nlinarith
  have hd'_ge : dMin - ηd ≤ d + δd := by
    have := neg_abs_le δd
    linarith
  have hS'_ge : sMin ≤ S' := by
    unfold S' projDenomSq
    have hmean : 0 ≤ (∑ j : Fin h, ((n + δn) j) ^ 2) / (h : ℝ) := by positivity
    have hsq : (dMin - ηd) ^ 2 ≤ (d + δd) ^ 2 := by nlinarith
    nlinarith
  have hS_diff : |S' - S| ≤ (2 * B * ηn + ηn ^ 2) + ε * (2 * dMax * ηd + ηd ^ 2) := by
    have hrew : S' - S =
        ((∑ j : Fin h, (n j + δn j) ^ 2) / (h : ℝ) - (∑ j : Fin h, (n j) ^ 2) / (h : ℝ)) +
          ε * ((d + δd) ^ 2 - d ^ 2) := by
      unfold S' S projDenomSq
      simp only [Pi.add_apply]
      ring
    rw [hrew]
    have h1 := mean_sq_perturbation_bound hh n δn B ηn hn hδn
    have h2 : |d| ≤ dMax := by rw [abs_of_pos (by linarith)]; exact hdMax
    have h3 := sq_perturbation_bound d δd dMax ηd h2 hδd
    calc
      |((∑ j : Fin h, (n j + δn j) ^ 2) / (h : ℝ) - (∑ j : Fin h, (n j) ^ 2) / (h : ℝ)) +
          ε * ((d + δd) ^ 2 - d ^ 2)|
          ≤ |(∑ j : Fin h, (n j + δn j) ^ 2) / (h : ℝ) - (∑ j : Fin h, (n j) ^ 2) / (h : ℝ)| +
            |ε * ((d + δd) ^ 2 - d ^ 2)| := abs_add_le _ _
      _ = |(∑ j : Fin h, (n j + δn j) ^ 2) / (h : ℝ) - (∑ j : Fin h, (n j) ^ 2) / (h : ℝ)| +
            ε * |(d + δd) ^ 2 - d ^ 2| := by rw [abs_mul, abs_of_pos hε]
      _ ≤ (2 * B * ηn + ηn ^ 2) + ε * (2 * dMax * ηd + ηd ^ 2) := by nlinarith
  have hlip := invSqrt_lipschitz hsMin_pos hS'_ge hS_ge
  have hsqrtS' : Real.sqrt sMin ≤ Real.sqrt S' := Real.sqrt_le_sqrt hS'_ge
  have hsqrtS'_pos : 0 < Real.sqrt S' := Real.sqrt_pos.mpr (lt_of_lt_of_le hsMin_pos hS'_ge)
  have hsqrt_sMin_pos : 0 < Real.sqrt sMin := Real.sqrt_pos.mpr hsMin_pos
  have hB_nonneg : 0 ≤ B := le_trans (abs_nonneg (n i)) (hn i)
  have hsplit : projRmsNorm (n + δn) (d + δd) ε i - projRmsNorm n d ε i =
      δn i / Real.sqrt S' + n i * ((Real.sqrt S')⁻¹ - (Real.sqrt S)⁻¹) := by
    unfold projRmsNorm
    simp only [Pi.add_apply, div_eq_mul_inv]
    ring
  rw [hsplit]
  calc
    |δn i / Real.sqrt S' + n i * ((Real.sqrt S')⁻¹ - (Real.sqrt S)⁻¹)|
        ≤ |δn i / Real.sqrt S'| + |n i * ((Real.sqrt S')⁻¹ - (Real.sqrt S)⁻¹)| := abs_add_le _ _
    _ = |δn i| / Real.sqrt S' + |n i| * |(Real.sqrt S')⁻¹ - (Real.sqrt S)⁻¹| := by
        rw [abs_div, abs_of_pos hsqrtS'_pos, abs_mul]
    _ ≤ ηn / Real.sqrt sMin + B * (|S' - S| / (2 * sMin * Real.sqrt sMin)) := by
        have ht1 : |δn i| / Real.sqrt S' ≤ ηn / Real.sqrt sMin := by
          calc
            |δn i| / Real.sqrt S' ≤ ηn / Real.sqrt S' :=
              div_le_div_of_nonneg_right (hδn i) (le_of_lt hsqrtS'_pos)
            _ ≤ ηn / Real.sqrt sMin :=
              div_le_div_of_nonneg_left (le_trans (abs_nonneg _) (hδn i)) hsqrt_sMin_pos hsqrtS'
        have ht2 : |n i| * |(Real.sqrt S')⁻¹ - (Real.sqrt S)⁻¹| ≤
            B * (|S' - S| / (2 * sMin * Real.sqrt sMin)) :=
          mul_le_mul (hn i) hlip (abs_nonneg _) hB_nonneg
        linarith
    _ ≤ ηn / Real.sqrt sMin +
          B * (((2 * B * ηn + ηn ^ 2) + ε * (2 * dMax * ηd + ηd ^ 2)) /
            (2 * sMin * Real.sqrt sMin)) := by
        have hdiv : |S' - S| / (2 * sMin * Real.sqrt sMin) ≤
            ((2 * B * ηn + ηn ^ 2) + ε * (2 * dMax * ηd + ηd ^ 2)) /
              (2 * sMin * Real.sqrt sMin) :=
          div_le_div_of_nonneg_right hS_diff (by positivity)
        have := mul_le_mul_of_nonneg_left hdiv hB_nonneg
        linarith
    _ = ηn / Real.sqrt sMin +
          B * ((2 * B * ηn + ηn ^ 2) + ε * (2 * dMax * ηd + ηd ^ 2)) /
            (2 * sMin * Real.sqrt sMin) := by ring

/-- A positive public rescaling preserves the projective RMSNorm value. -/
theorem projRmsNorm_common_scale {h : ℕ} (n : Fin h → ℝ)
    (d ε a : ℝ) (hd : 0 < d) (hε : 0 < ε) (ha : 0 < a) :
    projRmsNorm (fun i => a * n i) (a * d) ε = projRmsNorm n d ε := by
  rw [← rmsNorm_projective_cancel _ (a * d) ε (mul_pos ha hd) hε,
    ← rmsNorm_projective_cancel n d ε hd hε]
  congr 1
  funext i
  field_simp [ne_of_gt ha, ne_of_gt hd]

noncomputable def rootNewton (s y : ℝ) : ℝ := y * (3 - s * y ^ 2) / 2

/-- Scaling can be moved to the initializer of the finite Newton polynomial. -/
theorem rootNewton_iterate_scale (a s z : ℝ) (k : ℕ) :
    (rootNewton s)^[k] (a * z) = a * (rootNewton (a ^ 2 * s))^[k] z := by
  induction k with
  | zero => rfl
  | succ k ih =>
    simp only [Function.iterate_succ_apply', ih, rootNewton]
    ring

end ExactAndPerturbation

section ResidualObstruction

/-- Projective arithmetic expression tracking denominator polynomial degree and mult depth. -/
inductive ProjExpr
  | var : ProjExpr
  | scale : ProjExpr → ProjExpr
  | addSame : ProjExpr → ProjExpr → ProjExpr
  | addCross : ProjExpr → ProjExpr → ProjExpr

/-- Polynomial degree of the denominator product under cross-multiplication
    `(n₁/d₁) + (n₂/d₂) = (d₂ n₁ + d₁ n₂) / (d₁ d₂)`. -/
def denomDegree : ProjExpr → ℕ
  | .var => 1
  | .scale e => denomDegree e
  | .addSame e₁ e₂ => max (denomDegree e₁) (denomDegree e₂)
  | .addCross e₁ e₂ => denomDegree e₁ + denomDegree e₂

/-- Multiplicative depth of the denominator product. -/
def denomDepth : ProjExpr → ℕ
  | .var => 0
  | .scale e => denomDepth e
  | .addSame e₁ e₂ => max (denomDepth e₁) (denomDepth e₂)
  | .addCross e₁ e₂ => max (denomDepth e₁) (denomDepth e₂) + 1

/-- Balanced binary tree of `k` levels of cross-denominator merges (e.g. `2^k` heads). -/
def balancedCross : ℕ → ProjExpr
  | 0 => .var
  | k + 1 => .addCross (balancedCross k) (balancedCross k)

/-- Linear residual chain of `k` cross-denominator merges. -/
def linearCross : ℕ → ProjExpr
  | 0 => .var
  | k + 1 => .addCross (linearCross k) .var

theorem balancedCross_degree_and_depth (k : ℕ) :
    denomDegree (balancedCross k) = 2 ^ k ∧ denomDepth (balancedCross k) = k := by
  induction k with
  | zero => simp [balancedCross, denomDegree, denomDepth]
  | succ k ih =>
    rcases ih with ⟨hdeg, hdep⟩
    constructor
    · simp only [balancedCross, denomDegree, hdeg]
      ring
    · simp only [balancedCross, denomDepth, hdep, max_self]

theorem linearCross_degree_and_depth (k : ℕ) :
    denomDegree (linearCross k) = k + 1 ∧ denomDepth (linearCross k) = k := by
  induction k with
  | zero => simp [linearCross, denomDegree, denomDepth]
  | succ k ih =>
    rcases ih with ⟨hdeg, hdep⟩
    constructor
    · simp only [linearCross, denomDegree, hdeg]
    · simp only [linearCross, denomDepth, hdep, Nat.max_zero]

end ResidualObstruction

end Mollu.ProjectiveRMSNorm
