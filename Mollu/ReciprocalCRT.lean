import Mathlib.Algebra.Order.Ring.Int
import Mathlib.Tactic.Linarith

namespace Mollu.ReciprocalCRT

/-- Truncating the reciprocal and the product underestimates by less than two words. -/
theorem lower_word_bounds
    (scale q y R a : ℤ) (scale_pos : 0 < scale) (q_pos : 0 < q)
    (word : 0 ≤ y ∧ y < scale)
    (recip_lo : q * R ≤ scale ^ 2) (recip_hi : scale ^ 2 < q * (R + 1))
    (round_lo : scale * a ≤ y * R) (round_hi : y * R < scale * (a + 1)) :
    q * a ≤ scale * y ∧ scale * y < q * (a + 2) := by
  have lo₁ := mul_le_mul_of_nonneg_left round_lo q_pos.le
  have lo₂ := mul_le_mul_of_nonneg_right recip_lo word.1
  have hi₁ := mul_le_mul_of_nonneg_right recip_hi.le word.1
  have hi₂ := (Int.mul_lt_mul_left q_pos).mpr round_hi
  have hi₃ := (Int.mul_lt_mul_left q_pos).mpr word.2
  refine ⟨(Int.mul_le_mul_left scale_pos).mp ?_, (Int.mul_lt_mul_left scale_pos).mp ?_⟩
  · linarith only [lo₁, lo₂]
  · linarith only [hi₁, hi₂, hi₃]

/-- The open upper end of an interval may reach the next digit without changing its floor. -/
theorem carry_of_guarded_interval
    (scale D size k r A Z : ℤ) (scale_pos : 0 < scale) (denominator_pos : 0 < D)
    (_size_nonnegative : 0 ≤ size) (residue_nonnegative : 0 ≤ r) (guard : r + size ≤ scale)
    (split : A = scale * k + r) (lower : D * A ≤ scale * Z) (upper : scale * Z < D * (A + size)) :
    Z / D = k := by
  have lo : D * (scale * k) ≤ scale * Z :=
    (mul_le_mul_of_nonneg_left (show scale * k ≤ A by omega) denominator_pos.le).trans lower
  have hi : scale * Z < D * (scale * k + scale) :=
    upper.trans_le (mul_le_mul_of_nonneg_left (show A + size ≤ scale * k + scale by omega) denominator_pos.le)
  refine (Int.ediv_eq_iff_of_pos denominator_pos).mpr ⟨?_, ?_⟩
  · exact (Int.mul_le_mul_left scale_pos).mp (by linarith only [lo])
  · exact (Int.mul_lt_mul_left scale_pos).mp (by linarith only [hi])

end Mollu.ReciprocalCRT
