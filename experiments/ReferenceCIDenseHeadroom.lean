import Mollu.ScaleCapacity
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum

open scoped BigOperators

namespace B305Witness

private def q : ℝ := 288230376150876161

private noncomputable def f : ℝ :=
  61054075535097315408522599734567719467 / 2417851639229258349412352

/-- Conditional on the ideal CI mean law, a repeated legal row whose centered
column 4 score is 5966 cannot meet a quarter-unit gate on all 4096 slots. -/
example (slot : Fin 4096 → ℝ) (c : ℝ)
    (centered : |c| ≤ q / 2)
    (mean : (∑ i, slot i) / 4096 = c / f) :
    ∃ i, 1 / 4 < |slot i - 5966| := by
  have hq : 0 < q := by norm_num [q]
  have hf : 0 < f := by norm_num [f]
  have hraw := Mollu.ScaleCapacity.centered_product_capacity q 1 (q / f) 1 1 c
    hq (by norm_num) (div_pos hq hf) (by norm_num) (by norm_num)
    (by simpa using centered)
  have hscale : q * 1 / (q / f) * 1 / 1 = f := by
    field_simp [ne_of_gt hq]
  rw [hscale] at hraw
  have hupper : c / f ≤ (q / f) / 2 := by
    simpa using (le_abs_self (c / f)).trans hraw
  have hgap : (q / f) / 2 < (5966 : ℝ) - 1 / 4 := by norm_num [q, f]
  by_contra! hall
  have h_each (i : Fin 4096) : (5966 : ℝ) - 1 / 4 ≤ slot i := by
    linarith [(abs_le.mp (hall i)).1]
  have h_sum := Finset.sum_le_sum (s := Finset.univ) (fun i _ => h_each i)
  rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul] at h_sum
  have h_mean : (5966 : ℝ) - 1 / 4 ≤ (∑ i, slot i) / 4096 := by
    rw [le_div_iff₀ (by norm_num : (0 : ℝ) < 4096)]
    linarith only [h_sum]
  rw [mean] at h_mean
  linarith

end B305Witness
