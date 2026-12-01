import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.SharedError

/-- A contrast uses the difference of the two sensitivities to each shared source. -/
theorem margin_abs_le {I : Type*} [Fintype I]
    (left right source : I → ℝ) (r₁ r₂ e₁ e₂ : ℝ)
    (unit : ∀ i, |source i| ≤ 1) (left_bound : |r₁| ≤ e₁)
    (right_bound : |r₂| ≤ e₂) :
    |((∑ i, left i * source i) + r₁) - ((∑ i, right i * source i) + r₂)| ≤
      (∑ i, |left i - right i|) + e₁ + e₂ := by
  have combine :
      ((∑ i, left i * source i) + r₁) - ((∑ i, right i * source i) + r₂) =
        (∑ i, (left i - right i) * source i) + (r₁ - r₂) := by
    simp only [sub_mul, Finset.sum_sub_distrib]
    ring
  have sources_bound :
      |∑ i, (left i - right i) * source i| ≤ ∑ i, |left i - right i| := by
    refine (Finset.abs_sum_le_sum_abs _ _).trans (Finset.sum_le_sum ?_)
    intro i _
    rw [abs_mul]
    exact mul_le_of_le_one_right (abs_nonneg _) (unit i)
  have residual_bound : |r₁ - r₂| ≤ e₁ + e₂ := by
    calc
      _ ≤ |r₁| + |r₂| := by simpa [sub_eq_add_neg] using abs_add_le r₁ (-r₂)
      _ ≤ _ := add_le_add left_bound right_bound
  rw [combine]
  calc
    _ ≤ |∑ i, (left i - right i) * source i| + |r₁ - r₂| := abs_add_le _ _
    _ ≤ _ := by linarith

end Mollu.SharedError
