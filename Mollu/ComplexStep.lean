import Mathlib.Data.Complex.BigOperators
import Mathlib.Data.Nat.Choose.Sum
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Ring

namespace Mollu.ComplexStep

open scoped BigOperators

private theorem im_i_pow (j : ℕ) :
    (Complex.I ^ j).im =
      if j % 2 = 1 then (-1 : ℝ) ^ (j / 2) else 0 := by
  have factor : Complex.I ^ j =
      (Complex.I ^ 2) ^ (j / 2) * Complex.I ^ (j % 2) := by
    rw [← pow_mul, ← pow_add, Nat.add_comm, Nat.mod_add_div]
  rw [factor, Complex.I_sq, show (-1 : ℂ) = ((-1 : ℝ) : ℂ) by simp,
    ← Complex.ofReal_pow]
  rcases Nat.mod_two_eq_zero_or_one j with even | odd
  · simp only [even, pow_zero, mul_one, Complex.ofReal_im, Nat.zero_ne_one, if_false]
  · simp only [odd, pow_one, Complex.mul_im, Complex.I_im, Complex.I_re, Complex.ofReal_re,
      Complex.ofReal_im, mul_zero, mul_one, add_zero, if_true]

/-- Only odd powers of the imaginary step contribute to the binomial sum. -/
theorem monomial_im_eq_odd_sum (n : ℕ) (x h : ℝ) :
    (((x : ℂ) + Complex.I * (h : ℂ)) ^ n).im =
      ∑ j ∈ Finset.range (n + 1),
        if j % 2 = 1 then
          (-1 : ℝ) ^ (j / 2) * (n.choose j : ℝ) * x ^ (n - j) * h ^ j
        else 0 := by
  rw [add_comm, add_pow, Complex.im_sum]
  refine Finset.sum_congr rfl fun j _ => ?_
  rw [mul_pow, ← Complex.ofReal_pow, ← Complex.ofReal_pow]
  simp only [Complex.mul_im, Complex.ofReal_im, Complex.ofReal_re,
    Complex.natCast_im, Complex.natCast_re, mul_zero, zero_add, im_i_pow]
  split
  · ring
  · simp

-- The cubic's finite-step remainder is nonzero.
example : ((((1 : ℝ) : ℂ) + Complex.I * ((1 / 2 : ℝ) : ℂ)) ^ 3).im -
    (3 / 2 : ℝ) = -1 / 8 := by
  rw [monomial_im_eq_odd_sum 3 1 (1 / 2)]
  norm_num [Finset.sum_range_succ]

end Mollu.ComplexStep
