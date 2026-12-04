import Mathlib.Algebra.Field.ZMod
import Lean.Elab.Tactic.Omega

namespace Mollu.CanonicalFieldSquare

/-- A field square determines a unique magnitude in the strict half interval. -/
theorem square_injective_on_half (p : ℕ) [Fact p.Prime] (a b : ℕ)
    (ha : 2 * a < p) (hb : 2 * b < p)
    (same : (a : ZMod p) ^ 2 = (b : ZMod p) ^ 2) : a = b := by
  have factored : ((a : ZMod p) + (b : ZMod p)) * ((a : ZMod p) - (b : ZMod p)) = 0 := by
    rw [← sq_sub_sq, same, sub_self]
  rcases mul_eq_zero.mp factored with hsum | hdiff
  · have hlt : a + b < p := by omega
    have cast_sum : ((a + b : ℕ) : ZMod p) = 0 := by
      simpa only [Nat.cast_add] using hsum
    have hzero : a + b = 0 := by
      simpa only [ZMod.val_natCast_of_lt hlt, ZMod.val_zero] using congrArg ZMod.val cast_sum
    omega
  · have alt : a < p := by omega
    have blt : b < p := by omega
    simpa only [ZMod.val_natCast_of_lt alt, ZMod.val_natCast_of_lt blt] using
      congrArg ZMod.val (sub_eq_zero.mp hdiff)

example (r : ℕ) (hr : 2 * r < 17) (sq : (r : ZMod 17) ^ 2 = (3 : ZMod 17) ^ 2) : r = 3 := by
  letI : Fact (Nat.Prime 17) := ⟨by decide⟩
  exact square_injective_on_half 17 r 3 hr (by decide) sq

end Mollu.CanonicalFieldSquare
