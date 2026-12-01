import Mathlib.Analysis.Complex.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.SharedScore

/-- The square error, followed by two distinct primitive residuals. -/
theorem square_error_envelope (x dx k r : ℂ) (X e K R : ℝ)
    (hx : ‖x‖ ≤ X) (hdx : ‖dx‖ ≤ e) (hk : ‖k‖ ≤ K) (hr : ‖r‖ ≤ R) :
    ‖((x + dx)^2 + k + r) - x^2‖ ≤ 2 * X * e + e^2 + K + R := by
  have hx0 : 0 ≤ X := (norm_nonneg x).trans hx
  have he0 : 0 ≤ e := (norm_nonneg dx).trans hdx
  have product : ‖x * dx‖ ≤ X * e := by
    rw [norm_mul]
    exact mul_le_mul hx hdx (norm_nonneg _) hx0
  have square : ‖dx ^ 2‖ ≤ e ^ 2 := by
    rw [norm_pow, pow_two, pow_two]
    exact mul_le_mul hdx hdx (norm_nonneg _) he0
  rw [show (x + dx)^2 + k + r - x^2 = (x * dx + x * dx + dx^2) + k + r by ring]
  calc
    _ ≤ ‖(x * dx + x * dx + dx^2) + k‖ + ‖r‖ := norm_add_le _ _
    _ ≤ ‖x * dx + x * dx + dx^2‖ + ‖k‖ + ‖r‖ :=
      by linarith [norm_add_le (x * dx + x * dx + dx^2) k]
    _ ≤ ‖x * dx + x * dx‖ + ‖dx^2‖ + ‖k‖ + ‖r‖ :=
      by linarith [norm_add_le (x * dx + x * dx) (dx^2)]
    _ ≤ 2 * X * e + e^2 + K + R := by linarith [norm_add_le (x * dx) (x * dx)]

/-- Only the real parts of the two published scores participate in the decision. -/
def contrast (s t : ℂ) : ℝ := ((2*s+t) - (s+2*t)).re

theorem contrast_decision (s t observedS observedT : ℂ) (es et : ℝ)
    (hs : ‖observedS - s‖ ≤ es) (ht : ‖observedT - t‖ ≤ et) :
    |contrast observedS observedT - contrast s t| ≤ es + et ∧
    (es + et < contrast observedS observedT → 0 < contrast s t) ∧
    (contrast observedS observedT < -(es + et) → contrast s t < 0) := by
  have simplify (a b : ℂ) : contrast a b = (a - b).re := by
    unfold contrast
    congr 1
    ring
  have rewrite :
      contrast observedS observedT - contrast s t = ((observedS - s) - (observedT - t)).re := by
    simp only [simplify, Complex.sub_re]
    ring
  have radius : |contrast observedS observedT - contrast s t| ≤ es + et := by
    rw [rewrite]
    exact (Complex.abs_re_le_norm _).trans
      ((norm_sub_le _ _).trans (add_le_add hs ht))
  obtain ⟨lo, hi⟩ := abs_le.mp radius
  exact ⟨radius, fun h => by linarith, fun h => by linarith⟩

end Mollu.SharedScore
