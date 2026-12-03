import Mollu.TorusResidue

namespace Mollu.DigitCoordinateProduct

/-- The endpoint stream has a distinct diagonal radix in the top plane. -/
theorem integral_top_reconstruction (b top ratio middle endpoints previous : ℤ)
    (radix_ratio : top * ratio = b) :
    top * (b * ratio * middle + b * endpoints - ratio * previous) =
      b * b * middle + b * top * endpoints - b * previous := by
  calc
    _ = b * (top * ratio) * middle + b * top * endpoints - (top * ratio) * previous := by ring
    _ = _ := by rw [radix_ratio]

/-- Keeping the low two words suffices for rounding back to one word. -/
theorem rounded_word_congruence (x q carry : ℤ) (hq : 0 < q) :
    TorusResidue.nearestWord (x + carry * (q * q)) q ≡ TorusResidue.nearestWord x q [ZMOD q] := by
  unfold TorusResidue.nearestWord
  rw [show 2 * (x + carry * (q * q)) + q = (2 * x + q) + (carry * q) * (2 * q) by ring,
    Int.add_mul_ediv_right _ _ (show 2 * q ≠ 0 by omega)]
  exact Int.modEq_of_dvd ⟨-carry, by ring⟩

/-- Public quantization using the same centered lift even at the upper endpoint. -/
def clippedWord (x step half : ℤ) : ℤ := min (half - 1) ((x + step / 2) / step)

theorem clipped_word_bounds (x step half : ℤ) (hs : 0 < step) (hh : 0 < half)
    (lo : -(half * step) ≤ x) (hi : x < half * step) :
    let y := clippedWord x step half;
    -half ≤ y ∧ y < half ∧ -step < x - step * y ∧ x - step * y < step := by
  let r := (x + step / 2) / step
  have hn : 0 ≤ step / 2 := by omega
  have ht : step / 2 < step := by omega
  have lower : -half ≤ r := (Int.le_ediv_iff_mul_le hs).mpr (by linarith [lo, hn])
  have rlo : r * step ≤ x + step / 2 := Int.ediv_mul_le _ (ne_of_gt hs)
  have rhi : x + step / 2 < (r + 1) * step :=
    (Int.ediv_lt_iff_lt_mul hs).mp (by dsimp [r]; omega)
  change -half ≤ min (half - 1) r ∧ min (half - 1) r < half ∧
    -step < x - step * min (half - 1) r ∧ x - step * min (half - 1) r < step
  by_cases fits : r ≤ half - 1
  · rw [min_eq_right fits, mul_comm step r, add_mul, one_mul] at *
    refine ⟨lower, by omega, ?_, ?_⟩ <;> linarith
  · rw [min_eq_left (le_of_not_ge fits), mul_comm step (half - 1), sub_mul, one_mul]
    have rhs := mul_le_mul_of_nonneg_right (show half ≤ r by omega) hs.le
    refine ⟨by omega, by omega, ?_, ?_⟩ <;> linarith

end Mollu.DigitCoordinateProduct
