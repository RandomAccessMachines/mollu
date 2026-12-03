import Mollu.BGVDecode

namespace Mollu.SharedGainAlignment

/-- A quotient whose numerator has one unscaled term retains that term's
plaintext divisibility obligation after the auxiliary prime is removed. -/
theorem quotient_dvd_iff {t p δ η d other : ℤ}
    (coprime : IsCoprime t p) (phase : p * δ = η * d + t * other) :
    t ∣ δ ↔ t ∣ η * d := by
  have cancel : (t ∣ p * δ) ↔ t ∣ δ :=
    ⟨fun h => coprime.dvd_of_dvd_mul_right (by simpa only [mul_comm p δ] using h),
      fun h => h.mul_left p⟩
  have remove : (t ∣ p * δ) ↔ t ∣ η * d := by
    rw [phase]
    constructor
    · intro h
      simpa only [add_sub_cancel_right] using dvd_sub h (dvd_mul_right t other)
    · intro h
      exact dvd_add h (dvd_mul_right t other)
  exact cancel.symm.trans remove

/-- If the integer argument is already in the decoder's centered range,
preserving its required residue is equivalent to aligning the unscaled term. -/
theorem no_wrap_residue_iff {t p r δ η d other : ℤ}
    (coprime : IsCoprime t p) (phase : p * δ = η * d + t * other) :
    (r + δ) % t = r % t ↔ t ∣ η * d := by
  change (r + δ) ≡ r [ZMOD t] ↔ _
  rw [Int.modEq_iff_dvd]
  have sub : r - (r + δ) = -δ := by omega
  rw [sub, dvd_neg]
  exact quotient_dvd_iff coprime phase

end Mollu.SharedGainAlignment
