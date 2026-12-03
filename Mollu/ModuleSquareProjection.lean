import Mathlib.Algebra.Algebra.Basic
import Mathlib.Algebra.Module.LinearMap.Basic
import Mathlib.Tactic.LinearCombination

namespace Mollu.ModuleSquareProjection

/-- Linear access to the ambient secret and its square cannot in general implement
the square of a projected secret. The five witnesses are `0, 1, -1, x, -x`. -/
theorem no_affine_ambient_square_projection {S R : Type*} [Field S] [CommRing R] [Algebra S R]
    (π : R →ₗ[S] S) (x : R) (z : S) (two_ne : (2 : S) ≠ 0) (z_ne : z ≠ 0)
    (at_one : π 1 = 1) (at_x : π x = 0) (square : x ^ 2 = algebraMap S R z) :
    ¬ ∃ (c : S) (a b : R →ₗ[S] S), ∀ s : R,
      (π s) ^ 2 = c + a s + b (s ^ 2) := by
  rintro ⟨c, a, b, agree⟩
  have constant_zero : c = 0 := by simpa using (agree 0).symm
  have even_part (s : R) : (π s) ^ 2 = b (s ^ 2) := by
    have positive := agree s
    have negative := agree (-s)
    simp only [map_neg, neg_sq, constant_zero, zero_add] at positive negative
    have doubled : 2 * (π s) ^ 2 = 2 * b (s ^ 2) := by
      linear_combination positive + negative
    exact mul_left_cancel₀ two_ne doubled
  have one_value : b 1 = 1 := by simpa [at_one] using (even_part 1).symm
  have at_square : b (x ^ 2) = 0 := by simpa [at_x] using (even_part x).symm
  have at_scalar : b (algebraMap S R z) = z := by
    calc
      b (algebraMap S R z) = b (z • (1 : R)) := by rw [Algebra.smul_def, mul_one]
      _ = z := by simp [one_value]
  rw [square, at_scalar] at at_square
  exact z_ne at_square

end Mollu.ModuleSquareProjection
