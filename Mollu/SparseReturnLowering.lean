import Mollu.TraceSchedule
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

/-- One coefficient of a degree-two phase in the same negacyclic ring. -/
def quadraticPhaseCoeff {n : ℕ} (u₀ u₁ u₂ s : Fin n → ℤ) (k : Fin n) : ℤ :=
  u₀ k + productCoeff u₁ s k + productCoeff u₂ (productCoeff s s) k

/-- Rounded division uses the canonical representative of each auxiliary residue. -/
def lowerCentered {n : ℕ} (P : ℤ) (u : Fin n → ℤ) (k : Fin n) : ℤ :=
  (u k - TraceSchedule.centeredRemainder P (u k)) / P

/-- Lowering a realized quadratic phase retains all three remainder components. -/
theorem lower_degree_two_centered {n : ℕ} (P Q : ℤ)
    (u₀ u₁ u₂ s v e : Fin n → ℤ) (hP : 0 < P) (odd : P % 2 = 1) (k : Fin n)
    (phase : P * Q ∣ quadraticPhaseCoeff u₀ u₁ u₂ s k - (P * v k + e k)) :
    let residual := e k - quadraticPhaseCoeff
      (TraceSchedule.centeredRemainder P ∘ u₀)
      (TraceSchedule.centeredRemainder P ∘ u₁)
      (TraceSchedule.centeredRemainder P ∘ u₂) s k
    (P ∣ residual) ∧
      (Q ∣ quadraticPhaseCoeff (lowerCentered P u₀) (lowerCentered P u₁)
        (lowerCentered P u₂) s k - (v k + residual / P)) := by
  let ρ (u : Fin n → ℤ) := TraceSchedule.centeredRemainder P ∘ u
  let retained := quadraticPhaseCoeff (lowerCentered P u₀) (lowerCentered P u₁)
    (lowerCentered P u₂) s k
  let residual := e k - quadraticPhaseCoeff (ρ u₀) (ρ u₁) (ρ u₂) s k
  change (P ∣ residual) ∧ (Q ∣ retained - (v k + residual / P))
  have decompose (u : Fin n → ℤ) (i : Fin n) :
      u i = ρ u i + P * lowerCentered P u i := by
    obtain ⟨_, _, _, division⟩ := TraceSchedule.centered_remainder_correct P (u i) hP odd
    change u i = TraceSchedule.centeredRemainder P (u i) + P * lowerCentered P u i
    rw [lowerCentered, division]
    ring
  have expanded : quadraticPhaseCoeff u₀ u₁ u₂ s k =
      quadraticPhaseCoeff (ρ u₀) (ρ u₁) (ρ u₂) s k + P * retained := by
    unfold retained quadraticPhaseCoeff
    rw [decompose u₀ k,
      productCoeff_decompose _ _ _ _ _ (decompose u₁) k,
      productCoeff_decompose _ _ _ _ _ (decompose u₂) k]
    ring
  obtain ⟨m, multiple⟩ := phase
  have residue_eq : residual = P * (retained - v k - Q * m) := by
    calc
      residual = -(quadraticPhaseCoeff u₀ u₁ u₂ s k - (P * v k + e k)) +
          P * (retained - v k) := by
        rw [expanded]
        dsimp [residual]
        ring
      _ = _ := by rw [multiple]; ring
  refine ⟨⟨_, residue_eq⟩, ⟨m, ?_⟩⟩
  rw [residue_eq, Int.mul_ediv_cancel_left _ hP.ne']
  ring

end Mollu.SparseReturnLowering
