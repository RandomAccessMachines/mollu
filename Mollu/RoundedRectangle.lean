import Mathlib.Data.Int.ModEq
import Mathlib.Tactic.LinearCombination
import Mathlib.Tactic.Ring

namespace Mollu.RoundedRectangle

/-- Four centered drops of a modular affine rectangle have a signed mixed carry. -/
theorem centered_drop_mixed_carry (q d h00 h10 h01 h11 l00 l10 l01 l11 r00 r10 r01 r11 : ℤ)
    (hd : 0 < d)
    (drop00 : h00 = d * l00 + r00) (drop10 : h10 = d * l10 + r10)
    (drop01 : h01 = d * l01 + r01) (drop11 : h11 = d * l11 + r11)
    (center00 : 1 - d ≤ 2 * r00 ∧ 2 * r00 ≤ d - 1)
    (center10 : 1 - d ≤ 2 * r10 ∧ 2 * r10 ≤ d - 1)
    (center01 : 1 - d ≤ 2 * r01 ∧ 2 * r01 ≤ d - 1)
    (center11 : 1 - d ≤ 2 * r11 ∧ 2 * r11 ≤ d - 1)
    (affine : h10 + h01 ≡ h11 + h00 [ZMOD q * d]) :
    ∃ c : ℤ, (-1 ≤ c ∧ c ≤ 1) ∧ d * c = r10 + r01 - r11 - r00 ∧
      (l11 + l00 - l10 - l01) ≡ c [ZMOD q] := by
  obtain ⟨k, lift⟩ := Int.modEq_iff_dvd.mp affine
  let c := l11 + l00 - l10 - l01 - q * k
  have carry : d * c = r10 + r01 - r11 - r00 := by
    rw [drop00, drop10, drop01, drop11] at lift
    dsimp only [c]
    linear_combination lift
  have lower : -(2 * d) < d * c := by omega
  have upper : d * c < 2 * d := by omega
  have lowerCarry : -1 ≤ c := by
    by_contra! h
    have hmul := mul_le_mul_of_nonneg_left (show c ≤ -2 by omega) (le_of_lt hd)
    rw [show d * (-2) = -(2 * d) by ring] at hmul
    exact (not_lt_of_ge hmul) lower
  have upperCarry : c ≤ 1 := by
    by_contra! h
    have hmul := mul_le_mul_of_nonneg_left (show 2 ≤ c by omega) (le_of_lt hd)
    rw [mul_comm d 2] at hmul
    exact (not_lt_of_ge hmul) upper
  refine ⟨c, ⟨lowerCarry, upperCarry⟩, carry, Int.modEq_iff_dvd.mpr ⟨-k, ?_⟩⟩
  dsimp only [c]
  ring

end Mollu.RoundedRectangle
