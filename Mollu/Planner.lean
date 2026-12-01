import Mathlib.Algebra.Order.BigOperators.Group.Finset

namespace Mollu.Planner

/-- Offset demands encode absence by zero and level ℓ by ℓ + 1. -/
def join {K : Type*} (left right : K → ℕ) : K → ℕ :=
  fun k => max (left k) (right k)

/-- One price per offset, charged at its greatest demanded level. -/
def totalPrice {K : Type*} [Fintype K] (price : K → ℕ → ℕ) (demand : K → ℕ) : ℕ :=
  ∑ k, price k (demand k)

theorem demand_dominance {K : Type*} [Fintype K] (price : K → ℕ → ℕ)
    (monotone : ∀ k, Monotone (price k)) (f g future : K → ℕ)
    (h : ∀ k, f k ≤ g k) :
    (∀ k, join f future k ≤ join g future k) ∧
      totalPrice price (join f future) ≤ totalPrice price (join g future) := by
  have hj (k : K) : join f future k ≤ join g future k := max_le_max (h k) le_rfl
  exact ⟨hj, Finset.sum_le_sum fun k _ => monotone k (hj k)⟩

end Mollu.Planner
