import Mathlib.Data.Int.Basic
import Lean.Elab.Tactic.Omega

namespace Mollu.SignedActivation

def ternaryThreshold (t x : ℤ) : ℤ :=
  if x ≤ -t then -1 else if t ≤ x then 1 else 0

/-- Adjacent negacyclic aliases on `[-r, r]` agree exactly at strides at
least `r + t` for the signed ternary threshold with `1 ≤ t ≤ r`. -/
theorem ternaryThreshold_compatible_iff (t r m : ℤ)
    (ht : 1 ≤ t) (htr : t ≤ r) (hm : 1 ≤ m) :
    (∀ x : ℤ, -r ≤ x → x + m ≤ r →
      ternaryThreshold t (x + m) = -ternaryThreshold t x) ↔ r + t ≤ m := by
  constructor
  · intro compatible
    by_contra stride
    let x := -min r (m + t - 1)
    have start : -r ≤ x ∧ x ≤ -t := by
      have hlo := Int.min_le_left r (m + t - 1)
      have hhi : t ≤ min r (m + t - 1) := Int.le_min.mpr ⟨htr, by omega⟩
      dsimp [x]
      omega
    have shifted : -t < x + m ∧ x + m < t := by
      have hlo := Int.min_le_right r (m + t - 1)
      have hhi : m - t + 1 ≤ min r (m + t - 1) := Int.le_min.mpr ⟨by omega, by omega⟩
      dsimp [x]
      omega
    have conflict := compatible x start.1 (by omega)
    simp [ternaryThreshold, start.2, Int.not_le_of_gt shifted.1, Int.not_le_of_gt shifted.2]
      at conflict
  · intro stride x hx hy
    have left : x ≤ -t := by omega
    have right : t ≤ x + m := by omega
    have positive : ¬ x + m ≤ -t := by omega
    simp [ternaryThreshold, left, right, positive]

end Mollu.SignedActivation
