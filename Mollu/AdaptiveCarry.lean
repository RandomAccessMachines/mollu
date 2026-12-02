import Mollu.TraceExact
import Mathlib.Tactic.Linarith

namespace Mollu.AdaptiveCarry

-- The frozen interface includes positive q and weight, which follow the word layout.
-- The interval calculation uses only the positive defect and the residue range.
set_option linter.unusedVariables false in
/-- Using the next power of two gives a directed estimate with an open upper error bound. -/
theorem shift_interval
    (scale q weight y : ℤ) (q_pos : 0 < q) (weight_pos : 0 < weight)
    (defect_pos : 0 < scale - q * weight) (range : 0 ≤ y ∧ y < q) :
    q * (weight * y) ≤ scale * y ∧
      scale * y < q * (weight * y + (scale - q * weight)) := by
  have lower := mul_nonneg defect_pos.le range.1
  have upper := (Int.mul_lt_mul_left defect_pos).mpr range.2
  constructor
  · linarith only [lower]
  · linarith only [upper]

/-- A short centered residual modulo two limbs determines the ambiguous carry. -/
theorem carry_from_two_limbs
    (scale pair omitted size k r Z z : ℤ)
    (scale_pos : 0 < scale) (pair_pos : 0 < pair) (omitted_pos : 0 < omitted)
    (size_range : 0 < size ∧ size ≤ scale) (r_range : 0 ≤ r ∧ r < scale)
    (ambiguous : scale < r + size) (closeness : 2 * size * omitted ≤ scale)
    (lower : (pair * omitted) * (scale * k + r) ≤ scale * Z)
    (upper : scale * Z < (pair * omitted) * (scale * k + r + size))
    (z_lower : -pair < 2 * z) (z_upper : 2 * z < pair)
    (residue : pair ∣ z - (Z - (k + 1) * (pair * omitted))) :
    Z / (pair * omitted) = if z < 0 then k else k + 1 := by
  let D := pair * omitted
  let near := Z - (k + 1) * D
  have d_pos : 0 < D := mul_pos pair_pos omitted_pos
  have interval_lo : D * (r - scale) ≤ scale * near := by
    dsimp [D, near]
    linarith only [lower]
  have interval_hi : scale * near < D * (r + size - scale) := by
    dsimp [D, near]
    linarith only [upper]
  have short_lo : D * (-size) < scale * near :=
    ((Int.mul_lt_mul_left d_pos).mpr (by omega)).trans_le interval_lo
  have short_hi : scale * near < D * size :=
    interval_hi.trans ((Int.mul_lt_mul_left d_pos).mpr (by omega))
  have width := mul_le_mul_of_nonneg_right closeness pair_pos.le
  have near_lo : -pair < 2 * near := (Int.mul_lt_mul_left scale_pos).mp (by
    dsimp [D] at short_lo
    linarith only [short_lo, width])
  have near_hi : 2 * near < pair := (Int.mul_lt_mul_left scale_pos).mp (by
    dsimp [D] at short_hi
    linarith only [short_hi, width])
  have hz : z = near :=
    TraceExact.centered_representative_unique pair z near pair_pos z_lower z_upper
      near_lo near_hi residue
  have lo : k * D ≤ Z := (Int.mul_le_mul_left scale_pos).mp (by
    have addend := mul_nonneg d_pos.le r_range.1
    dsimp [D] at addend ⊢
    linarith only [lower, addend])
  have hi : Z < (k + 1) * D + D := (Int.mul_lt_mul_left scale_pos).mp (by
    have extra := (Int.mul_lt_mul_left d_pos).mpr (show r + size < 2 * scale by omega)
    dsimp [D] at extra ⊢
    linarith only [upper, extra])
  by_cases negative : z < 0
  · rw [if_pos negative]
    refine (Int.ediv_eq_iff_of_pos d_pos).mpr ⟨lo, ?_⟩
    have sign : near < 0 := hz ▸ negative
    dsimp [near] at sign
    linarith only [sign]
  · rw [if_neg negative]
    refine (Int.ediv_eq_iff_of_pos d_pos).mpr ⟨?_, hi⟩
    have sign : 0 ≤ near := hz ▸ le_of_not_gt negative
    exact sub_nonneg.mp sign

end Mollu.AdaptiveCarry
