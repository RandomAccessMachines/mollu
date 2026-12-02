import Mathlib.Data.Int.Basic
import Mathlib.Algebra.Field.Basic
import Mathlib.Algebra.Ring.Int.Defs
import Lean.Elab.Tactic.Omega

namespace Mollu.ParityProjection

def paritySign (x : ℤ) : ℤ := if x % 2 = 0 then 1 else -1

theorem four_mul_floor (x : ℤ) :
    4 * (x / 2) = 2 * x - 1 + paritySign x := by
  unfold paritySign
  split <;> omega

theorem paritySign_add (x y : ℤ) :
    paritySign (x + y) = paritySign x * paritySign y := by
  by_cases hx : x % 2 = 0
  · by_cases hy : y % 2 = 0
    · have hxy : (x + y) % 2 = 0 := by omega
      simp [paritySign, hx, hy, hxy]
    · have hxy : (x + y) % 2 ≠ 0 := by omega
      simp [paritySign, hx, hy, hxy]
  · by_cases hy : y % 2 = 0
    · have hxy : (x + y) % 2 ≠ 0 := by omega
      simp [paritySign, hx, hy, hxy]
    · have hxy : (x + y) % 2 = 0 := by omega
      simp [paritySign, hx, hy, hxy]

theorem paritySign_weight (w x : ℤ) :
    paritySign (w * x) = if w % 2 = 0 then 1 else paritySign x := by
  unfold paritySign
  rw [Int.mul_emod]
  by_cases hw : w % 2 = 0
  · simp [hw]
  · have hone : w % 2 = 1 := by omega
    simp [hone]

theorem cast_floor_via_parity {F : Type*} [Field F] (x : ℤ) (hfour : (4 : F) ≠ 0) :
    ((x / 2 : ℤ) : F) = (2 * (x : F) - 1 + (paritySign x : F)) / 4 := by
  apply (eq_div_iff hfour).2
  simpa only [Int.cast_mul, Int.cast_add, Int.cast_sub, Int.cast_ofNat, Int.cast_one, mul_comm]
    using congrArg (fun n : ℤ => (n : F)) (four_mul_floor x)

end Mollu.ParityProjection
