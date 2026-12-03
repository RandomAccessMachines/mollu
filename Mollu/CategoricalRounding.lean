import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Ring

namespace Mollu.CategoricalRounding

/-- Increment of the five-state variance numerator after one ceiling flip. -/
theorem variance_numerator_flip (sum squares error step : ℤ) :
    5 * (squares + (error + step)^2 - error^2) - (sum + step)^2 -
      (5 * squares - sum^2) = step * (2 * (5 * error - sum) + 4 * step) := by
  ring

/-- Fold zero-state exponents into the body while preserving each selection. -/
theorem normalize_zero_choice {B : Type*} (blocks : Finset B) (body : ℝ)
    (chosen zero : B → ℝ) :
    (body + ∑ i ∈ blocks, zero i) + (∑ i ∈ blocks, (chosen i - zero i)) =
      body + ∑ i ∈ blocks, chosen i := by
  simp only [Finset.sum_sub_distrib]
  ring

/-- Split the plus-sign phase error into body rounding and centered block errors. -/
theorem compensated_phase_error {B : Type*} (blocks : Finset B) (body roundedBody : ℝ)
    (original chosen mean : B → ℝ) :
    (roundedBody + ∑ i ∈ blocks, chosen i) -
      (body + ∑ i ∈ blocks, original i) =
        (roundedBody - (body - ∑ i ∈ blocks, mean i)) +
          ∑ i ∈ blocks, (chosen i - original i - mean i) := by
  simp only [Finset.sum_sub_distrib]
  ring

end Mollu.CategoricalRounding
