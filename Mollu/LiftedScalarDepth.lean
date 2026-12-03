import Mollu.RawSelectorDepth
import Mathlib.Topology.Algebra.Polynomial
import Mathlib.Topology.Order.IntermediateValue

namespace Mollu.LiftedScalarDepth

open Polynomial

/-- Sixty-six alternating samples across a fixed midpoint force depth at least seven. -/
theorem b180_depth (c : Mollu.RawSelectorDepth.Circuit ℝ) (midpoint : ℝ)
    (inputs : Fin 66 → ℝ) (ordered : StrictMono inputs)
    (alternating : ∀ i : Fin 65,
      (c.polynomial.eval (inputs i.castSucc) - midpoint) *
        (c.polynomial.eval (inputs i.succ) - midpoint) < 0) :
    7 ≤ c.depth := by
  let p := c.polynomial - C midpoint
  have opposite (i : Fin 65) : p.eval (inputs i.castSucc) * p.eval (inputs i.succ) < 0 := by
    simpa [p] using alternating i
  have nonzero : p ≠ 0 := by
    intro zero
    simpa [zero] using opposite 0
  have root_exists (i : Fin 65) :
      ∃ x ∈ Set.Ioo (inputs i.castSucc) (inputs i.succ), p.eval x = 0 := by
    have adjacent : i.castSucc < i.succ := by
      exact Nat.lt_succ_self i.val
    have ordered_pair := (ordered adjacent).le
    rcases mul_neg_iff.mp (opposite i) with ⟨positive, negative⟩ | ⟨negative, positive⟩
    · exact intermediate_value_Ioo' ordered_pair p.continuous.continuousOn ⟨negative, positive⟩
    · exact intermediate_value_Ioo ordered_pair p.continuous.continuousOn ⟨negative, positive⟩
  choose root properties using root_exists
  have root_order : StrictMono root := by
    intro i j step
    have separated : i.succ ≤ j.castSucc := Nat.succ_le_iff.mpr step
    have left : root i < inputs i.succ := (properties i).1.2
    have right : inputs j.castSucc < root j := (properties j).1.1
    exact left.trans_le ((ordered.monotone separated).trans right.le)
  let roots := Finset.univ.image root
  have count : roots.card = 65 := by
    rw [show roots = Finset.univ.image root from rfl, Finset.card_image_of_injective _ root_order.injective]
    simp
  have root_bound : roots.card ≤ p.natDegree := by
    apply Polynomial.card_le_degree_of_subset_roots
    intro x member
    have in_image := Finset.mem_def.2 member
    change x ∈ Finset.univ.image root at in_image
    obtain ⟨i, _, rfl⟩ := Finset.mem_image.mp in_image
    exact (Polynomial.mem_roots nonzero).2 (properties i).2
  have degree_bound : p.natDegree ≤ c.polynomial.natDegree := by
    simp [p]
  by_contra h
  have depth_at_most_six : c.depth ≤ 6 := by omega
  have power_bound : 2 ^ c.depth ≤ 2 ^ 6 := Nat.pow_le_pow_right (by decide) depth_at_most_six
  have impossible : 65 ≤ 2 ^ 6 := by
    rw [← count]
    exact root_bound.trans (degree_bound.trans (c.natDegree_polynomial_le.trans power_bound))
  omega

end Mollu.LiftedScalarDepth
