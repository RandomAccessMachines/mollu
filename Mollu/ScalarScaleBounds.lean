import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith

namespace Mollu.ScalarScaleBounds

/-- Conditional upper bound on the log scale after the stock upper giant drop.
    The executable certificate binds the widths and guard to the fixed schedule. -/
theorem upper_giant_log_bound (f z x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 : ℝ)
    (hf : 24 ≤ f) (hz : z ≤ 33)
    (width : x2 + x3 + x4 + x5 + x6 + x7 + x8 + x9 + x10 + x11 + x12 + x13 ≤
      430 - 774143 / 4096 + f - 20)
    (inverse : 15 * f ≤ x2 + 2 * x3 + 4 * x4 + 8 * x5 + z)
    (p1 : 16 ≤ x6)
    (p2 : 136486 / 4096 ≤ x6 + x7)
    (p3 : 214668 / 4096 ≤ x6 + x7 + x8)
    (p6 : 459953 / 4096 ≤ x2 + x6 + x7 + x8 + x9 + x10)
    (p8 : 628491 / 4096 ≤ x2 + x3 + x6 + x7 + x8 + x9 + x10 + x11)
    (p10 : 802772 / 4096 ≤ x2 + x3 + x4 + x6 + x7 + x8 + x9 + x10 + x11 + x12) :
    let u := -(127 / 8) * f + (x6 + 2 * x7 + 4 * x8) / 8 +
      x9 + x10 + 2 * x11 + 4 * x12 + 8 * x13
    u ≤ 101059 / 8192 - (183 / 8) * (f - 24) ∧ u < 13 := by
  dsimp
  constructor
  · linarith only [hz, width, inverse, p1, p2, p3, p6, p8, p10]
  · linarith only [hf, hz, width, inverse, p1, p2, p3, p6, p8, p10]

end Mollu.ScalarScaleBounds
