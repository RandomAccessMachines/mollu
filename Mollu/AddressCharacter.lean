import Mollu.RawSelectorDepth

namespace Mollu.AddressCharacter

open Polynomial

/-- Three protected radix-16 digits need just two integer thresholds for division by 15. -/
theorem fold_divisor (a b c : ℤ) (nonnegative : 0 ≤ a + b + c) (bounded : a + b + c < 45) :
    (256 * a + 16 * b + c) / 15 =
      17 * a + b + (if 15 ≤ a + b + c then 1 else 0) +
        (if 30 ≤ a + b + c then 1 else 0) := by
  rw [show 256 * a + 16 * b + c = (a + b + c) + (17 * a + b) * 15 by omega,
    Int.add_mul_ediv_right _ _ (by decide : (15 : ℤ) ≠ 0)]
  split <;> split <;> omega

/-- A scalar circuit whose nonzero output follows an exact multiplicative shift law
must accommodate every admitted input as a root of its translated-polynomial difference. -/
theorem translation_count_le_depth {F : Type*} [Field F]
    (c : RawSelectorDepth.Circuit F) (inputs : Finset F) (shift factor : F)
    (nonidentity : factor ≠ 1) (nonzero : c.polynomial ≠ 0)
    (law : ∀ x ∈ inputs, c.polynomial.eval (x + shift) = factor * c.polynomial.eval x) :
    inputs.card ≤ 2 ^ c.depth := by
  let substitution : F[X] := X + C shift
  let difference := c.polynomial.comp substitution - C factor * c.polynomial
  have substitution_degree : substitution.natDegree = 1 := natDegree_X_add_C _
  have shifted_leading : (c.polynomial.comp substitution).leadingCoeff = c.polynomial.leadingCoeff := by
    rw [leadingCoeff_comp (by rw [substitution_degree]; decide)]
    simp [substitution, leadingCoeff_X_add_C]
  have scaled_leading : (C factor * c.polynomial).leadingCoeff = factor * c.polynomial.leadingCoeff := by
    by_cases zero_factor : factor = 0
    · simp [zero_factor]
    · exact leadingCoeff_C_mul_of_isUnit (isUnit_iff_ne_zero.mpr zero_factor) _
  have difference_nonzero : difference ≠ 0 := by
    intro zero
    have equal := congrArg leadingCoeff (sub_eq_zero.mp zero)
    rw [shifted_leading, scaled_leading] at equal
    have cancel : (1 : F) * c.polynomial.leadingCoeff = factor * c.polynomial.leadingCoeff := by
      simpa only [one_mul] using equal
    exact nonidentity (mul_right_cancel₀ (leadingCoeff_ne_zero.mpr nonzero) cancel).symm
  have root_count : inputs.card ≤ difference.natDegree := by
    apply card_le_degree_of_subset_roots
    intro x hx
    exact (mem_roots difference_nonzero).mpr (by
      simp [difference, substitution, eval_comp, law x (Finset.mem_def.mp hx)])
  have degree_bound : difference.natDegree ≤ c.polynomial.natDegree := by
    apply (natDegree_sub_le _ _).trans
    rw [natDegree_comp, substitution_degree, mul_one]
    exact max_le le_rfl (natDegree_C_mul_le _ _)
  exact root_count.trans (degree_bound.trans c.natDegree_polynomial_le)

end Mollu.AddressCharacter
