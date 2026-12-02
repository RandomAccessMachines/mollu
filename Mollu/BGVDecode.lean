import Mollu.Phase
import Mathlib.RingTheory.Coprime.Basic

namespace Mollu.BGVDecode

/-- The quotient removed by the single-limb centered representative. -/
def wrapQuotient (q x : ℤ) : ℤ := (x + q / 2) / q

/-- Exact phase decoding is insensitive precisely to wraps divisible by the plaintext modulus. -/
theorem centered_decode_exact_iff (q t m e : ℤ) (coprime : IsCoprime t q) :
    MaskReuse.centered q (m + t * e) ≡ m [ZMOD t] ↔
      t ∣ wrapQuotient q (m + t * e) := by
  have center : MaskReuse.centered q (m + t * e) =
      m + t * e - wrapQuotient q (m + t * e) * q := by
    unfold MaskReuse.centered wrapQuotient
    have divide := Int.emod_add_ediv_mul (m + t * e + q / 2) q
    omega
  have message : m + t * e ≡ m [ZMOD t] := by
    simpa only [add_zero] using (dvd_mul_right t e).modEq_zero_int.add_left m
  calc
    MaskReuse.centered q (m + t * e) ≡ m [ZMOD t] ↔
      MaskReuse.centered q (m + t * e) ≡ m + t * e [ZMOD t] :=
        ⟨fun h => h.trans message.symm, fun h => h.trans message⟩
    _ ↔ t ∣ wrapQuotient q (m + t * e) * q := by
      rw [center, Int.modEq_iff_dvd, sub_sub_cancel]
    _ ↔ t ∣ wrapQuotient q (m + t * e) :=
      ⟨coprime.dvd_of_dvd_mul_right, fun h => h.mul_right q⟩

/-- A positive error on a zero message can force a nonzero decoded coefficient. -/
theorem zero_message_wrap_failure (q t e : ℤ) (fits : t < q) (he : 0 < e ∧ e < t)
    (wraps : q < 2 * (t * e)) (coprime : IsCoprime t q) :
    ¬ MaskReuse.centered q (t * e) ≡ 0 [ZMOD t] := by
  have hq : 0 < q := by omega
  have lower : 1 ≤ wrapQuotient q (t * e) :=
    (Int.le_ediv_iff_mul_le hq).2 (by rw [one_mul]; omega)
  have upper : wrapQuotient q (t * e) < e + 1 :=
    (Int.ediv_lt_iff_lt_mul hq).2 (by
      have mul_lt := mul_lt_mul_of_pos_right fits he.1
      have half_lt : q / 2 < q := by omega
      rw [add_mul, mul_comm e q, one_mul]
      omega)
  intro equal
  have divisible : t ∣ wrapQuotient q (t * e) := by
    simpa only [zero_add] using (centered_decode_exact_iff q t 0 e coprime).mp
      (by simpa only [zero_add] using equal)
  have small : wrapQuotient q (t * e) < t := by omega
  have remainder := Int.emod_eq_of_lt (by omega : 0 ≤ wrapQuotient q (t * e)) small
  have zero := Int.emod_eq_zero_of_dvd divisible
  rw [remainder] at zero
  omega

/-- Opposite allowed errors may make two different plaintext coefficients indistinguishable. -/
theorem phase_support_collision (q t e : ℤ) (lower : q < 2 * (t * e))
    (upper : 2 * (t * e) < q + t) :
    ∃ m : ℤ, 0 < m ∧ m < t ∧ t * e ≡ m + t * (-e) [ZMOD q] := by
  refine ⟨2 * (t * e) - q, by omega, by omega, Int.modEq_of_dvd ?_⟩
  exact ⟨-1, by ring⟩

example : ¬ MaskReuse.centered 2305843009213317121 (166951923053936641 * 7) ≡
    0 [ZMOD 166951923053936641] := by decide

example : ¬ MaskReuse.centered 2305843009213317121 (166951923054542849 * 7) ≡
    0 [ZMOD 166951923054542849] := by decide

example : ∃ m : ℤ, 0 < m ∧ m < 166951923053936641 ∧
    166951923053936641 * 7 ≡ m + 166951923053936641 * (-7) [ZMOD 2305843009208795137] :=
  phase_support_collision 2305843009208795137 166951923053936641 7 (by decide) (by decide)

example : ∃ m : ℤ, 0 < m ∧ m < 166951923054542849 ∧
    166951923054542849 * 7 ≡ m + 166951923054542849 * (-7) [ZMOD 2305843009208795137] :=
  phase_support_collision 2305843009208795137 166951923054542849 7 (by decide) (by decide)

end Mollu.BGVDecode
