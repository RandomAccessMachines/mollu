import Mathlib.Data.Real.Basic
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity

namespace Mollu.ScaleCapacity

/-- A constant coefficient at its centered bound limits the decoded mean
    after a ratio-preserving switch, a product, and ordinary rescale. -/
theorem centered_product_capacity (q d torus units value c : ℝ)
    (hq : 0 < q) (hd : 0 < d) (ht : 0 < torus) (hu : 0 < units)
    (hv : 0 < value) (hcenter : |c| ≤ q / (2 * d)) :
    |c / ((q * units / torus) * value / d)| ≤ torus / (2 * units * value) := by
  have hscale : 0 < (q * units / torus) * value / d := by positivity
  calc
    |c / ((q * units / torus) * value / d)| = |c| / ((q * units / torus) * value / d) := by
      rw [abs_div, abs_of_pos hscale]
    _ ≤ (q / (2 * d)) / ((q * units / torus) * value / d) :=
      div_le_div_of_nonneg_right hcenter hscale.le
    _ = torus / (2 * units * value) := by
      field_simp

end Mollu.ScaleCapacity
