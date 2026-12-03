import Mathlib.Algebra.BigOperators.Group.Finset.Piecewise
import Mathlib.Algebra.BigOperators.Group.Finset.Sigma
import Mathlib.Algebra.BigOperators.Ring.Finset

namespace Mollu.NibbleSelection

open scoped BigOperators

/-- Multiplying the two finite one-hot vectors selects one table entry at each grade. -/
theorem select_coefficients {R A B K : Type*} [CommSemiring R]
    [Fintype A] [Fintype B] [DecidableEq A] [DecidableEq B]
    (table : A → B → K → R) (i : A) (j : B) (k : K) :
    (∑ a, ∑ b, (if a = i then 1 else 0) * (if b = j then 1 else 0) * table a b k) =
      table i j k := by
  calc
    _ = ∑ a, (if a = i then 1 else 0) *
        (∑ b, (if b = j then 1 else 0) * table a b k) := by
      simp only [Finset.mul_sum, mul_assoc]
    _ = _ := by
      simp only [ite_mul, one_mul, zero_mul, Fintype.sum_ite_eq']

/-- The weighted coefficient contraction can be taken inside the two selector sums. -/
theorem contract_selection {R A B K : Type*} [CommSemiring R]
    [Fintype A] [Fintype B] [Fintype K]
    (table : A → B → K → R) (high : A → R) (low : B → R) (weight : K → R) :
    (∑ k, (∑ a, ∑ b, high a * low b * table a b k) * weight k) =
      ∑ a, ∑ b, high a * low b * (∑ k, table a b k * weight k) := by
  simp only [Finset.sum_mul, Finset.mul_sum, mul_assoc]
  exact Finset.sum_comm_cycle.symm

end Mollu.NibbleSelection
