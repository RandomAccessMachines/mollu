import Mathlib.Algebra.BigOperators.Group.Finset.Basic

namespace Mollu.ResidueFold

open scoped BigOperators

/-- One rotate/add doubles the number of shifts accumulated at each slot. -/
def fold {R : Type*} [Add R] (period : ℕ) : ℕ → (ℕ → R) → ℕ → R
  | 0, f, s => f s
  | t + 1, f, s => fold period t f s + fold period t f (s + period * 2 ^ t)

theorem fold_eq_sum {R : Type*} [AddCommMonoid R] (period t : ℕ)
    (f : ℕ → R) (s : ℕ) :
    fold period t f s = ∑ i ∈ Finset.range (2 ^ t), f (s + period * i) := by
  induction t generalizing s with
  | zero => simp [fold]
  | succ t ih =>
    rw [fold, ih s, ih (s + period * 2 ^ t), pow_succ, Nat.mul_two,
      Finset.sum_range_add]
    congr 1
    apply Finset.sum_congr rfl
    intro i _
    rw [Nat.mul_add, Nat.add_assoc]

/-- Multiplication by 33 is its own inverse on feature indices modulo 64. -/
theorem odd_stride_residue (g k : ℕ) :
    (33 * (64 * g + (33 * k) % 64)) % 64 = k % 64 := by
  omega

end Mollu.ResidueFold
