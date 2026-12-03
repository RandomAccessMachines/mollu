import Mathlib.NumberTheory.LegendreSymbol.Basic
import Mathlib.Tactic.NormNum.Prime
import Mathlib.Tactic.ReduceModChar

namespace Mollu.BGVSquareScale

/-- In this split field the prime consumed by the delayed drop is a nonsquare.
Thus squaring a uniformly scaled residual and then dividing its scale by that
prime cannot give unit scale. -/
theorem no_unit_square_scale_split_field (s : ZMod 14155777) :
    s ^ 2 ≠ (549755486209 : ZMod 14155777) := by
  letI : Fact (Nat.Prime 14155777) := ⟨by norm_num⟩
  have hNonzero : (549755486209 : ZMod 14155777) ≠ 0 := by
    change ¬ (((549755486209 : ℕ) : ZMod 14155777) = ((0 : ℕ) : ZMod 14155777))
    rw [ZMod.natCast_eq_natCast_iff']
    norm_num
  have eulerValue : (549755486209 : ZMod 14155777) ^ (14155777 / 2 : ℕ) = 14155776 := by
    change (549755486209 : ZMod 14155777) ^ (7077888 : ℕ) = 14155776
    reduce_mod_char
  intro hSquare
  have hSquare' : IsSquare (549755486209 : ZMod 14155777) :=
    ⟨s, by simpa only [pow_two] using hSquare.symm⟩
  have hEuler := (ZMod.euler_criterion 14155777 hNonzero).mp hSquare'
  rw [eulerValue] at hEuler
  have distinct : (14155776 : ZMod 14155777) ≠ 1 := by
    change ¬ (((14155776 : ℕ) : ZMod 14155777) = ((1 : ℕ) : ZMod 14155777))
    rw [ZMod.natCast_eq_natCast_iff']
    norm_num
  exact distinct hEuler

end Mollu.BGVSquareScale
