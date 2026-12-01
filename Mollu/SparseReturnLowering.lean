import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.Ring.Int
import Mathlib.Tactic.Ring

namespace Mollu.SparseReturnLowering

open scoped BigOperators

/-- One coefficient of the product modulo X^n + 1 over the integers. -/
def productCoeff {n : ℕ} (a b : Fin n → ℤ) (k : Fin n) : ℤ :=
  ∑ i : Fin n, ∑ j : Fin n,
    (if i.val + j.val = k.val then 1 else if i.val + j.val = n + k.val then -1 else 0)
      * a i * b j

private theorem productCoeff_decompose {n : ℕ} (P : ℤ)
    (a b c s : Fin n → ℤ) (decompose : ∀ i, a i = b i + P * c i) (k : Fin n) :
    productCoeff a s k = productCoeff b s k + P * productCoeff c s k := by
  unfold productCoeff
  simp only [Finset.mul_sum, ← Finset.sum_add_distrib]
  apply Finset.sum_congr rfl
  intro i _
  apply Finset.sum_congr rfl
  intro j _
  rw [decompose i]
  ring

/-- Exact integer error quotient and retained-basis congruence after component lowering. -/
theorem lower_integer_phase {n : ℕ} (P Q : ℤ)
    (u₀ u₁ ρ₀ ρ₁ s v e : Fin n → ℤ) (Pnonzero : P ≠ 0)
    (phase : ∀ k, P * Q ∣ u₀ k + productCoeff u₁ s k - (P * v k + e k))
    (remainder₀ : ∀ k, P ∣ u₀ k - ρ₀ k)
    (remainder₁ : ∀ k, P ∣ u₁ k - ρ₁ k) (k : Fin n) :
    (P ∣ e k - ρ₀ k - productCoeff ρ₁ s k) ∧
    (Q ∣ (u₀ k - ρ₀ k) / P + productCoeff (fun j => (u₁ j - ρ₁ j) / P) s k -
      (v k + (e k - ρ₀ k - productCoeff ρ₁ s k) / P)) := by
  let l₀ (i : Fin n) := (u₀ i - ρ₀ i) / P
  let l₁ (i : Fin n) := (u₁ i - ρ₁ i) / P
  let numerator := e k - ρ₀ k - productCoeff ρ₁ s k
  have lift₀ : u₀ k = ρ₀ k + P * l₀ k := by
    rw [mul_comm P, Int.ediv_mul_cancel (remainder₀ k)]
    ring
  have lift₁ (i : Fin n) : u₁ i = ρ₁ i + P * l₁ i := by
    rw [mul_comm P, Int.ediv_mul_cancel (remainder₁ i)]
    ring
  have expanded : u₀ k + productCoeff u₁ s k =
      ρ₀ k + productCoeff ρ₁ s k + P * (l₀ k + productCoeff l₁ s k) := by
    rw [lift₀, productCoeff_decompose P u₁ ρ₁ l₁ s lift₁ k]
    ring
  obtain ⟨multiple, phase_multiple⟩ := phase k
  have error_eq : numerator = P * (l₀ k + productCoeff l₁ s k - v k - Q * multiple) := by
    calc
      numerator =
          -(u₀ k + productCoeff u₁ s k - (P * v k + e k)) +
            P * (l₀ k + productCoeff l₁ s k - v k) := by
        rw [expanded]
        dsimp [numerator]
        ring
      _ = _ := by rw [phase_multiple]; ring
  refine ⟨⟨_, error_eq⟩, ⟨multiple, ?_⟩⟩
  change l₀ k + productCoeff l₁ s k - (v k + numerator / P) = Q * multiple
  rw [error_eq, Int.mul_ediv_cancel_left _ Pnonzero]
  ring

end Mollu.SparseReturnLowering
