import Mollu.Diagonal
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Real.Basic

namespace Mollu.Diagonal

variable {G : Type*} [Fintype G] [AddCommGroup G]

/-- Absolute row sum, in slot units. -/
def rowGain (a : Table G ℝ) (i : G) : ℝ :=
  ∑ k : G, |a k i|

theorem apply_error_le (a : Table G ℝ) (x y : G → ℝ) (ε : ℝ)
    (inputError : ∀ i, |x i - y i| ≤ ε) (i : G) :
    |apply a x i - apply a y i| ≤ rowGain a i * ε := by
  classical
  calc
    |apply a x i - apply a y i| = |∑ k : G, a k i * (x (i + k) - y (i + k))| := by
      simp only [apply, mul_sub, Finset.sum_sub_distrib]
    _ ≤ ∑ k : G, |a k i * (x (i + k) - y (i + k))| := Finset.abs_sum_le_sum_abs _ _
    _ ≤ rowGain a i * ε := by
      simp only [rowGain, Finset.sum_mul, abs_mul]
      exact Finset.sum_le_sum fun k _ =>
        mul_le_mul_of_nonneg_left (inputError _) (abs_nonneg _)

/-- The incoming approximation error survives fusion, with the gain of the composed row. -/
theorem fusion_error_le (a t : Table G ℝ) (observed ideal perturbation : G → ℝ) (ε η : ℝ)
    (inputError : ∀ i, |observed i - ideal i| ≤ ε)
    (localError : ∀ i, |perturbation i| ≤ η) (i : G) :
    |apply (compose a t) observed i + perturbation i - apply a (apply t ideal) i| ≤
      rowGain (compose a t) i * ε + η := by
  rw [← apply_compose a t ideal i, add_sub_right_comm]
  exact (abs_add_le _ _).trans (add_le_add
    (apply_error_le (compose a t) observed ideal ε inputError i) (localError i))

end Mollu.Diagonal
