import Mathlib.Data.Nat.Basic

namespace Mollu.RNSPartition

/-- Farthest feasible advances cover every prefix in at most the number of steps
    of any other feasible partition, when taking a suffix preserves feasibility. -/
theorem endpoints_dominance (feasible : ℕ → ℕ → Prop)
    (suffix_feasible : ∀ ⦃i i' j⦄, i ≤ i' → i' ≤ j → feasible i j → feasible i' j)
    (greedy alternative : ℕ → ℕ) (same_start : greedy 0 = alternative 0)
    (monotone_step : ∀ k, greedy k ≤ greedy (k + 1))
    (farthest : ∀ k j, greedy k ≤ j → feasible (greedy k) j → j ≤ greedy (k + 1))
    (alternative_step : ∀ k, feasible (alternative k) (alternative (k + 1))) (k : ℕ) :
    alternative k ≤ greedy k := by
  induction k with
  | zero => rw [same_start]
  | succ k previous =>
    by_cases within : alternative (k + 1) ≤ greedy k
    · exact Nat.le_trans within (monotone_step k)
    · have reach : greedy k ≤ alternative (k + 1) := Nat.le_of_lt (Nat.lt_of_not_ge within)
      exact farthest k _ reach (suffix_feasible previous reach (alternative_step k))

end Mollu.RNSPartition
