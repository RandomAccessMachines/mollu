import Mollu.BGVTerminalDrop

namespace Mollu.BGVPhaseCorrection

/-- A small physical phase correction cannot repair a distant centered BGV residual. -/
theorem distant_coefficient_cannot_be_repaired
    (q t m d δ B : ℤ) (hq : 0 < q) (odd : q % 2 = 1) (ht : 0 < t)
    (coprime : IsCoprime t q) (message : 0 ≤ m ∧ m < t) (centered : 2 * |d| < q)
    (correction : |δ| ≤ B) (gap : q + 2 * t * (B + 1) < 2 * t * |d|) :
    ¬ MaskReuse.centered q (m + t * (d + δ)) ≡ m [ZMOD t] := by
  intro decodes
  obtain ⟨k, hk⟩ := (BGVDecode.centered_decode_exact_iff q t m (d + δ) coprime).mp decodes
  let x := m + t * (d + δ)
  let v := d + δ - q * k
  have lift : MaskReuse.centered q x = m + t * v := by
    change (x + q / 2) % q - q / 2 = m + t * v
    have hquot : (x + q / 2) / q = t * k := hk
    have div := Int.emod_add_mul_ediv (x + q / 2) q
    rw [hquot] at div
    dsimp [x, v] at div ⊢
    linarith only [div]
  have center_abs : 2 * |MaskReuse.centered q x| < q := by
    have rlo := Int.emod_nonneg (x + q / 2) (ne_of_gt hq)
    have rhi := Int.emod_lt_of_pos (x + q / 2) hq
    rw [← abs_of_pos (show (0 : ℤ) < 2 by decide), ← abs_mul, abs_lt]
    unfold MaskReuse.centered
    omega
  have nearest : |d| ≤ |d - q * k| := by
    by_cases hzero : k = 0
    · simp [hzero]
    have hkl : 1 ≤ |k| := by
      have h := abs_pos.mpr hzero
      omega
    have hdist : q ≤ q * |k| := by
      simpa only [mul_one] using mul_le_mul_of_nonneg_left hkl hq.le
    have tri := abs_sub_le d 0 (d - q * k)
    have difference : d - (d - q * k) = q * k := by ring
    rw [difference, abs_mul, abs_of_pos hq, sub_zero, zero_sub, abs_neg] at tri
    linarith only [centered, hdist, tri]
  have change_bound : |d| ≤ |v| + B := by
    have tri := abs_sub_le v 0 δ
    have difference : v - δ = d - q * k := by dsimp [v]; ring
    rw [difference, sub_zero, zero_sub, abs_neg] at tri
    linarith only [nearest, tri, correction]
  have decoded_bound : t * |v| ≤ |MaskReuse.centered q x| + m := by
    have tri := abs_sub_le (MaskReuse.centered q x) 0 m
    have difference : MaskReuse.centered q x - m = t * v := by rw [lift]; ring
    rw [difference, abs_mul, abs_of_pos ht, sub_zero, zero_sub, abs_neg, abs_of_nonneg message.1] at tri
    exact tri
  have total := mul_le_mul_of_nonneg_left change_bound (show 0 ≤ 2 * t by positivity)
  linarith only [gap, total, decoded_bound, center_abs, message.2]

end Mollu.BGVPhaseCorrection
