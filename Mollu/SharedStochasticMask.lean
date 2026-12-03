import Mathlib.Tactic.Ring

namespace Mollu.SharedStochasticMask

/-- Round a lifted mask word to a multiple of the positive step using a coin
    in the integer interval `[0, step)`. Integer division is Euclidean. -/
def roundWord (step a u : ℤ) : ℤ :=
  step * (a / step + if u < a % step then 1 else 0)

private theorem roundWord_error (step a u : ℤ) :
    roundWord step a u - a = (if u < a % step then step else 0) - a % step := by
  by_cases hu : u < a % step
  · simp only [roundWord, if_pos hu]
    rw [Int.emod_def]
    ring
  · simp only [roundWord, if_neg hu]
    rw [Int.emod_def]
    ring

/-- Negative extraction can negate a stored rounded mask word. The matching
    coin for independently describing the negative input is `step - 1 - u`. -/
theorem roundWord_neg_reflect (step a u : ℤ) (hstep : 0 < step)
    (hu₀ : 0 ≤ u) (hu₁ : u < step) :
    roundWord step (-a) (step - 1 - u) = -roundWord step a u := by
  have hstepAbs : (step.natAbs : ℤ) = step := Int.natAbs_of_nonneg hstep.le
  have herr : roundWord step (-a) (step - 1 - u) - (-a) =
      -(roundWord step a u - a) := by
    simp only [roundWord_error, Int.neg_emod, hstepAbs]
    by_cases hd : step ∣ a
    · have hr : a % step = 0 := Int.emod_eq_zero_of_dvd hd
      have hcoin : ¬ step - 1 - u < 0 := by omega
      simp [hd, hr, hcoin, not_lt_of_ge hu₀]
    · simp only [if_neg hd]
      by_cases hcoin : u < a % step
      · have hreflect : ¬ step - 1 - u < step - a % step := by omega
        rw [if_pos hcoin, if_neg hreflect]
        ring
      · have hreflect : step - 1 - u < step - a % step := by omega
        rw [if_neg hcoin, if_pos hreflect]
        ring
  omega

/-- The first `a % step` uniform coin choices and the remaining choices have
    opposite weighted errors. At remainder zero only the second has weight. -/
theorem weighted_rounding_error_zero (step a : ℤ) (hstep : 0 < step) :
    (a % step) * (roundWord step a 0 - a) +
      (step - a % step) * (roundWord step a (a % step) - a) = 0 := by
  simp only [roundWord_error, lt_irrefl, if_false]
  by_cases hr : 0 < a % step
  · rw [if_pos hr]
    ring
  · rw [if_neg hr]
    have hr₀ : a % step = 0 := le_antisymm (le_of_not_gt hr) (Int.emod_nonneg a hstep.ne')
    simp [hr₀]

example : roundWord 8 11 2 = 16 ∧ roundWord 8 (-11) 5 = -16 := by decide
example : roundWord 8 11 3 = 8 ∧ roundWord 8 (-11) 4 = -8 := by decide
example : roundWord 8 16 7 = 16 ∧ roundWord 8 (-16) 0 = -16 := by decide

end Mollu.SharedStochasticMask
