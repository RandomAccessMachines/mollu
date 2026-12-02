import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.Ring.Int
import Mathlib.Tactic.Ring

namespace Mollu.KeylessColumns

open scoped BigOperators

/-- Evaluating the five normalized coefficient words gives the squared normalized phase. -/
theorem normalized_square_two {R : Type*} [CommRing R] (t a b c s : R) :
    t * (t * a ^ 2 + t * (2 * a * b) * s + t * (b ^ 2 + 2 * a * c) * s ^ 2
      + t * (2 * b * c) * s ^ 3 + t * c ^ 2 * s ^ 4) =
      (t * (a + b * s + c * s ^ 2)) ^ 2 := by
  ring

/-- Scalar lowering acts termwise on the phase when each realized word satisfies its
quotient and remainder relation. The statement assumes that relation for the full words,
including their error terms. -/
theorem normalized_lower_phase {R I : Type*} [CommRing R] [Fintype I]
    (q t s : R) (power : I → ℕ) (before after remainder : I → R)
    (lower : ∀ i, q * after i = before i - remainder i) :
    q * (t * (∑ i, after i * s ^ power i)) =
      t * (∑ i, before i * s ^ power i) - t * (∑ i, remainder i * s ^ power i) := by
  calc
    q * (t * (∑ i, after i * s ^ power i)) = t * (∑ i, (q * after i) * s ^ power i) := by
      rw [mul_left_comm q t, Finset.mul_sum]
      simp only [mul_assoc]
    _ = t * (∑ i, (before i - remainder i) * s ^ power i) := by
      simp only [lower]
    _ = _ := by
      simp only [sub_mul, Finset.sum_sub_distrib, mul_sub]

example :
    (3 : ℤ) * (3 * 2 ^ 2 + 3 * (2 * 2 * (-1)) * 2 + 3 * ((-1) ^ 2 + 2 * 2 * 4) * 2 ^ 2
      + 3 * (2 * (-1) * 4) * 2 ^ 3 + 3 * 4 ^ 2 * 2 ^ 4) = 2304 := by
  rw [normalized_square_two]
  norm_num

-- For q = 5, the signed remainders on these three powers are 1, 0, and -1.
example :
    (5 : ℤ) * (3 * (∑ i : Fin 3, (2 * (i.val : ℤ) ^ 2 - 5) * (-2) ^ i.val)) =
      3 * (∑ i : Fin 3, (10 * (i.val : ℤ) ^ 2 - (i.val : ℤ) - 24) * (-2) ^ i.val)
        - 3 * (∑ i : Fin 3, (1 - (i.val : ℤ)) * (-2) ^ i.val) := by
  refine normalized_lower_phase 5 3 (-2) Fin.val _ _ _ ?_
  intro i
  ring

end Mollu.KeylessColumns
