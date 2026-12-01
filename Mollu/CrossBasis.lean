import Mathlib.Algebra.Order.Group.Unbundled.Int
import Mathlib.Algebra.Order.Ring.Abs
import Mathlib.Tactic.Linarith

namespace Mollu.CrossBasis

/-- Worst-case unit residual after a scalar normalization of a dropped factor. -/
theorem unit_error_scalar_lower_bound (factor modulus scalar : ℤ)
    (factor_gt_one : 1 < factor) (modulus_positive : 0 < modulus)
    (inverse : modulus ∣ factor * scalar - 1) :
    modulus - 1 ≤ factor * |scalar| := by
  have factor_positive : 0 < factor := by omega
  have nonzero : factor * scalar - 1 ≠ 0 := by
    intro zero
    have product : factor * scalar = 1 := by omega
    by_cases positive : 0 < scalar
    · have lower : factor * 1 ≤ factor * scalar :=
        mul_le_mul_of_nonneg_left (by omega) factor_positive.le
      omega
    · have upper : factor * scalar ≤ 0 :=
        mul_nonpos_of_nonneg_of_nonpos factor_positive.le (by omega)
      omega
  obtain ⟨k, hk⟩ := inverse
  have k_nonzero : k ≠ 0 := by
    intro zero
    exact nonzero (by simpa [zero] using hk)
  have lower : modulus ≤ |factor * scalar - 1| := by
    rw [hk, abs_mul, abs_of_pos modulus_positive]
    simpa using mul_le_mul_of_nonneg_left (Int.one_le_abs k_nonzero) modulus_positive.le
  have upper : |factor * scalar - 1| ≤ factor * |scalar| + 1 := by
    simpa [sub_eq_add_neg, abs_mul, abs_of_pos factor_positive] using
      abs_add_le (factor * scalar) (-1)
  omega

end Mollu.CrossBasis
