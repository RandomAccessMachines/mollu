import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Tactic.Ring

namespace Mollu.StripedAffine

open scoped BigOperators

/-- Parity selects the weight order for the two halves of the periodic input at a row anchor. -/
theorem anchor_pair_dot {R : Type*} [CommSemiring R] (m row : ℕ)
    (x w : ℕ → R) (periodic : ∀ i, x (i + 2 * m) = x i) :
    (∑ i ∈ Finset.range m,
      ((if row % 2 = 0 then w i else w (i + m)) * x (row * m + i) +
       (if row % 2 = 0 then w (i + m) else w i) * x (row * m + i + m))) =
      ∑ i ∈ Finset.range (2 * m), w i * x i := by
  have repeatPeriod (k i : ℕ) : x (i + k * (2 * m)) = x i := by
    induction k with
    | zero => simp
    | succ k ih => rw [Nat.succ_mul, ← Nat.add_assoc, periodic, ih]
  have rowParts := Nat.mod_add_div row 2
  rw [show 2 * m = m + m by omega, Finset.sum_range_add, ← Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro i _
  by_cases even : row % 2 = 0
  · have rowEven : row = 2 * (row / 2) := by omega
    have atRow (j : ℕ) : x (row * m + j) = x j := by
      rw [show row * m + j = j + (row / 2) * (2 * m) by
        conv_lhs => rw [rowEven]
        ring, repeatPeriod]
    rw [if_pos even, if_pos even, atRow i,
      show row * m + i + m = row * m + (i + m) by omega,
      atRow (i + m), Nat.add_comm m i]
  · have rowOdd : row = 2 * (row / 2) + 1 := by omega
    have atFirst : x (row * m + i) = x (i + m) := by
      rw [show row * m + i = (i + m) + (row / 2) * (2 * m) by
        conv_lhs => rw [rowOdd]
        ring, repeatPeriod]
    have atSecond : x (row * m + i + m) = x i := by
      rw [show row * m + i + m = i + (row / 2 + 1) * (2 * m) by
        conv_lhs => rw [rowOdd]
        ring, repeatPeriod]
    rw [if_neg even, if_neg even, atFirst, atSecond, Nat.add_comm m i, add_comm]

end Mollu.StripedAffine
