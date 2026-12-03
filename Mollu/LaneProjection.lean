import Mathlib.Algebra.Algebra.Defs
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.Ring.Int
import Mathlib.LinearAlgebra.Prod
import Lean.Elab.Tactic.Omega
import Mathlib.RingTheory.Int.Basic
import Mathlib.Tactic.LinearCombination

namespace Mollu.LaneProjection

/-- Projecting a phase with a decomposed secret contracts all the projected masks. -/
theorem projected_phase {R A B I : Type*} [CommRing R] [CommRing A] [Algebra R A]
    [AddCommMonoid B] [Module R B] [Fintype I] (project : A →ₗ[R] B)
    (body mask : A) (basis : I → A) (secret : I → R) :
    project (body + mask * (∑ i, secret i • basis i)) =
      project body + ∑ i, secret i • project (mask * basis i) := by
  rw [Finset.mul_sum, map_add, map_sum]
  simp only [Algebra.mul_smul_comm, map_smul]

/-- A selected grade fixes the contributing mask grade and its single carry. -/
theorem unique_grade_index {d i r k : ℕ} (hi : i < d) (hr : r < d) (_hk : k < d)
    (selected : (i + r) % d = k) :
    i = (if r ≤ k then k - r else d + k - r) ∧
      i + r = (if r ≤ k then k else k + d) := by
  by_cases noWrap : i + r < d
  · rw [Nat.mod_eq_of_lt noWrap] at selected
    simp [show r ≤ k by omega]
    omega
  · have wrap : d ≤ i + r := by omega
    rw [Nat.mod_eq_sub_mod wrap, Nat.mod_eq_of_lt (by omega : i + r - d < d)] at selected
    simp [show ¬ r ≤ k by omega]
    omega

private theorem eq_zero_of_dvd_int {x n : ℤ} (lower : -n < x) (upper : x < n)
    (divides : n ∣ x) : x = 0 := by
  by_contra nonzero
  have distance : |x| < n := abs_lt.mpr ⟨lower, upper⟩
  have bound := Int.le_abs_of_dvd nonzero divides
  omega

/-- The two-tap value stencil has no cross-feature or negacyclic wrap alias. -/
theorem no_feature_alias (F m i j f g w : ℤ) (hF : 0 < F) (hm : 0 < m)
    (hi : 0 ≤ i ∧ i < m) (hj : 0 ≤ j ∧ j < m)
    (hf : 0 ≤ f ∧ f < F) (hg : 0 ≤ g ∧ g < F)
    (same : (i - j) * F + g - f = F * m * w) : i = j ∧ g = f ∧ w = 0 := by
  have featureDivides : F ∣ g - f := by
    refine ⟨m * w - (i - j), ?_⟩
    linear_combination same
  have feature : g = f := by
    have zero := eq_zero_of_dvd_int (by omega) (by omega) featureDivides
    omega
  have scaled : F * (i - j) = F * (m * w) := by
    rw [feature] at same
    linear_combination same
  have difference := mul_left_cancel₀ (ne_of_gt hF) scaled
  have indexDivides : m ∣ i - j := ⟨w, difference⟩
  have index : i = j := by
    have zero := eq_zero_of_dvd_int (by omega) (by omega) indexDivides
    omega
  rw [index, sub_self, eq_comm, mul_eq_zero] at difference
  exact ⟨index, feature, difference.resolve_left (ne_of_gt hm)⟩

end Mollu.LaneProjection
