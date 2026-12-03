import Mathlib.Algebra.Order.Ring.Abs
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.CarrierCarry

/-- A centered source phase and a bounded aggregate rounding error put the
rounded affine sum strictly inside the correct carry cell. -/
theorem rounded_carry_interior (p m z k eta v width : ℤ)
    (hp : 0 < p) (hm : 0 < m) (phase : z = p * k + eta)
    (guard : 6 * |eta| ≤ p) (rounding : 2 * |p * v - m * z| ≤ width * p)
    (margin : 3 * width < 2 * m) : 2 * |v - m * k| < m := by
  have numerator : p * (v - m * k) = (p * v - m * z) + m * eta := by
    rw [phase]
    ring
  have estimate : p * |v - m * k| ≤ |p * v - m * z| + m * |eta| := by
    calc
      p * |v - m * k| = |p * (v - m * k)| := by rw [abs_mul, abs_of_pos hp]
      _ = |p * v - m * z + m * eta| := by rw [numerator]
      _ ≤ |p * v - m * z| + |m * eta| := abs_add_le ..
      _ = |p * v - m * z| + m * |eta| := by rw [abs_mul, abs_of_pos hm]
  have guard_scaled := mul_le_mul_of_nonneg_left guard hm.le
  have margin_scaled := mul_lt_mul_of_pos_right margin hp
  have product_bound : p * (2 * |v - m * k|) < p * m := by
    nlinarith only [estimate, guard_scaled, margin_scaled, rounding]
  exact lt_of_mul_lt_mul_left product_bound hp.le

end Mollu.CarrierCarry
