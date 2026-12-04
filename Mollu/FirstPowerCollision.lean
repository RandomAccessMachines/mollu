import Mathlib.Analysis.Complex.Norm
import Mathlib.Data.Real.Sqrt
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum

namespace Mollu.FirstPowerCollision

def storedPower (word : ℤ) : ℤ :=
  (2 * (word - 233017)^2 - 16777216^2 + 86867969 / 2) / 86867969

theorem stored_power_collision :
    storedPower (-101945) = -3237679 ∧
    storedPower (-101932) = -3237679 := by
  norm_num [storedPower]

theorem first_power_decoder_misses (decode : ℤ → ℂ) :
    (1 / 2000 : ℝ) < ‖decode (storedPower (-101945)) - (Real.sqrt 32 : ℂ)‖ ∨
    (1 / 2000 : ℝ) <
      ‖decode (storedPower (-101932)) - (Real.sqrt (524288 / 16391) : ℂ)‖ := by
  obtain ⟨hl, hr⟩ := stored_power_collision
  rw [hl, hr]
  have high : (5656854 / 1000000 : ℝ) < Real.sqrt 32 :=
    (Real.lt_sqrt (by norm_num)).2 (by norm_num)
  have low : Real.sqrt (524288 / 16391) < (5655647 / 1000000 : ℝ) :=
    (Real.sqrt_lt' (by norm_num)).2 (by norm_num)
  by_contra! h
  have error_left : |(decode (-3237679)).re - Real.sqrt 32| ≤ (1 / 2000 : ℝ) := by
    simpa using (Complex.abs_re_le_norm
      (decode (-3237679) - (Real.sqrt 32 : ℂ))).trans h.1
  have error_right : |(decode (-3237679)).re - Real.sqrt (524288 / 16391)| ≤
      (1 / 2000 : ℝ) := by
    simpa using (Complex.abs_re_le_norm
      (decode (-3237679) - (Real.sqrt (524288 / 16391) : ℂ))).trans h.2
  linarith [(abs_le.mp error_left).1, (abs_le.mp error_right).2]

end Mollu.FirstPowerCollision
