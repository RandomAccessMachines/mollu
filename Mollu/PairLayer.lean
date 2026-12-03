import Lean.Elab.Tactic.Omega
import Mathlib.Data.Complex.Basic
import Mathlib.Tactic.Ring

namespace Mollu.PairLayer

/-- Among one head period of positive offsets, exactly one reads head zero. -/
theorem head_zero_offset (heads h i : ℕ) (hh : h < heads) (hi : i < heads) :
    (h + i) % heads = 0 ↔ i = (heads - h) % heads := by
  by_cases hz : h = 0
  · simp [hz, Nat.mod_eq_of_lt hi]
  have bound : heads - h < heads := by omega
  rw [Nat.mod_eq_of_lt bound]
  constructor
  · intro source
    by_cases near : h + i < heads
    · rw [Nat.mod_eq_of_lt near] at source
      omega
    · have split : h + i = (h + i - heads) + heads := by omega
      rw [split, Nat.add_mod_right, Nat.mod_eq_of_lt (by omega)] at source
      omega
  · intro eq
    have sum : h + i = heads := by omega
    simp [sum]

/-- In feature-major order the selected head-zero offset can carry to the next feature. -/
theorem positive_fold_feature (heads features h f : ℕ) (hh : h < heads) :
    (heads * f + h + (heads - h) % heads) % (heads * features) =
      heads * ((f + if h = 0 then 0 else 1) % features) := by
  by_cases hz : h = 0
  · simp [hz, Nat.mul_mod_mul_left]
  · have subLt : heads - h < heads := by omega
    have sum : h + (heads - h) = heads := by omega
    rw [if_neg hz, Nat.mod_eq_of_lt subLt, Nat.add_assoc, sum, ← Nat.mul_succ, Nat.mul_mod_mul_left]

/-- A paired complex slot can provide independent real input columns to two complex-linear planes. -/
theorem two_plane (a b : ℂ) (x y : ℝ) :
    (a - Complex.I * b) / 2 * ((x : ℂ) + Complex.I * (y : ℂ)) +
      (a + Complex.I * b) / 2 * star ((x : ℂ) + Complex.I * (y : ℂ)) = a * x + b * y := by
  have conj : star ((x : ℂ) + Complex.I * (y : ℂ)) = (x : ℂ) - Complex.I * (y : ℂ) := by
    simp [star_add, star_mul, sub_eq_add_neg, mul_comm]
  rw [conj]
  calc
    _ = a * x + b * y - b * y * (Complex.I ^ 2 + 1) := by ring
    _ = _ := by simp [Complex.I_sq]

end Mollu.PairLayer
