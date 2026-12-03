import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Ring

namespace Mollu.MomentCertificate

/-- An annihilating linear functional on observable rows gives a lower
bound after normalizing its coefficients in the `ℓ₁` norm. -/
theorem certificate_bound {I J : Type*} (samples : Finset I) (columns : Finset J)
    (weight target : I → ℝ) (moment : I → J → ℝ) (coeff : J → ℝ) (budget : ℝ)
    (annihilates : ∀ j ∈ columns, ∑ i ∈ samples, weight i * moment i j = 0)
    (uniform : ∀ i ∈ samples, |target i - ∑ j ∈ columns, coeff j * moment i j| ≤ budget) :
    |∑ i ∈ samples, weight i * target i| ≤ (∑ i ∈ samples, |weight i|) * budget := by
  classical
  have zero : ∑ i ∈ samples, weight i * (∑ j ∈ columns, coeff j * moment i j) = 0 := by
    calc
      _ = ∑ i ∈ samples, ∑ j ∈ columns, coeff j * (weight i * moment i j) := by
        apply Finset.sum_congr rfl
        intro i _
        rw [Finset.mul_sum]
        apply Finset.sum_congr rfl
        intro j _
        ring
      _ = ∑ j ∈ columns, ∑ i ∈ samples, coeff j * (weight i * moment i j) := Finset.sum_comm
      _ = 0 := by
        apply Finset.sum_eq_zero
        intro j hj
        rw [← Finset.mul_sum, annihilates j hj, mul_zero]
  have residual : (∑ i ∈ samples, weight i * target i) =
      ∑ i ∈ samples, weight i * (target i - ∑ j ∈ columns, coeff j * moment i j) := by
    simp only [mul_sub, Finset.sum_sub_distrib, zero, sub_zero]
  rw [residual, Finset.sum_mul]
  refine (Finset.abs_sum_le_sum_abs _ _).trans (Finset.sum_le_sum ?_)
  intro i hi
  rw [abs_mul]
  exact mul_le_mul_of_nonneg_left (uniform i hi) (abs_nonneg _)

/-- Strict separation forces an output coordinate to miss the uniform budget. -/
theorem refutes_uniform_bound {I J : Type*} (samples : Finset I) (columns : Finset J)
    (weight target : I → ℝ) (moment : I → J → ℝ) (coeff : J → ℝ) (budget : ℝ)
    (annihilates : ∀ j ∈ columns, ∑ i ∈ samples, weight i * moment i j = 0)
    (separates : (∑ i ∈ samples, |weight i|) * budget < |∑ i ∈ samples, weight i * target i|) :
    ∃ i ∈ samples, budget < |target i - ∑ j ∈ columns, coeff j * moment i j| := by
  by_contra h
  have uniform : ∀ i ∈ samples, |target i - ∑ j ∈ columns, coeff j * moment i j| ≤ budget := by
    intro i hi
    exact le_of_not_gt (fun violates => h ⟨i, hi, violates⟩)
  exact (not_lt_of_ge (certificate_bound samples columns weight target moment coeff budget annihilates uniform)) separates

end Mollu.MomentCertificate
