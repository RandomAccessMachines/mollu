import Mollu.SparseReturnLowering
import Mathlib.Tactic.Linarith

namespace Mollu.EarlyCarryQuotient

open SparseReturnLowering (productCoeff lowerCentered)
open scoped BigOperators

/-- Centered component division removes the lift carry from the raw signal. -/
theorem quotient_phase {n : ℕ} (P q : ℤ) (u₀ u₁ s J η : Fin n → ℤ)
    (hP : 0 < P) (odd : P % 2 = 1) (i : Fin n) (K : ℤ)
    (phase : ∀ k, P * q ∣ u₀ k + productCoeff u₁ s k - (P * J k + η k))
    (carry : TraceSchedule.centeredRemainder P (u₀ i) +
      productCoeff (TraceSchedule.centeredRemainder P ∘ u₁) s i = η i + P * K) :
    q ∣ lowerCentered P u₀ i + productCoeff (lowerCentered P u₁) s i - (J i - K) := by
  let ρ₀ := TraceSchedule.centeredRemainder P ∘ u₀
  let ρ₁ := TraceSchedule.centeredRemainder P ∘ u₁
  have rem₀ (j : Fin n) : P ∣ u₀ j - ρ₀ j :=
    (TraceSchedule.centered_remainder_correct P (u₀ j) hP odd).2.2.1
  have rem₁ (j : Fin n) : P ∣ u₁ j - ρ₁ j :=
    (TraceSchedule.centered_remainder_correct P (u₁ j) hP odd).2.2.1
  have residual : η i - ρ₀ i - productCoeff ρ₁ s i = P * (-K) := by
    change η i - TraceSchedule.centeredRemainder P (u₀ i) -
      productCoeff (TraceSchedule.centeredRemainder P ∘ u₁) s i = P * (-K)
    linarith only [carry]
  have lowered := (SparseReturnLowering.lower_integer_phase P q u₀ u₁ ρ₀ ρ₁ s J η
    hP.ne' phase rem₀ rem₁ i).2
  rw [residual, Int.mul_ediv_cancel_left _ hP.ne'] at lowered
  simpa only [lowerCentered, ρ₀, ρ₁, Function.comp_apply, sub_eq_add_neg] using lowered

/-- With only a constant ideal value, off-zero gain coefficients affect the
released residue only through value error terms carrying a factor of t. -/
theorem constant_weight_residue {n : ℕ} (zero : Fin n) (hzero : zero.val = 0)
    (t j d : ℤ) (g e : Fin n → ℤ) (gain : t ∣ g zero - j) :
    t ∣ productCoeff g (fun i => (if i = zero then d else 0) + t * e i) zero - j * d := by
  let value (i : Fin n) : ℤ := if i = zero then d else 0
  have split : productCoeff g (fun i => value i + t * e i) zero =
      productCoeff g value zero + t * productCoeff g e zero := by
    unfold productCoeff
    simp only [Finset.mul_sum, ← Finset.sum_add_distrib]
    apply Finset.sum_congr rfl
    intro a _
    apply Finset.sum_congr rfl
    intro b _
    ring
  have signal : productCoeff g value zero = g zero * d := by
    unfold productCoeff
    simp only [value, mul_ite, mul_zero, Finset.sum_ite_eq', Finset.mem_univ, if_true]
    have ha (a : Fin n) : a.val = 0 ↔ a = zero := by
      simp [← hzero, Fin.ext_iff]
    simp [ha, fun a : Fin n => ne_of_lt a.isLt]
  obtain ⟨c, hc⟩ := gain
  have hg : g zero = j + t * c := by linarith only [hc]
  change t ∣ productCoeff g (fun i => value i + t * e i) zero - j * d
  rw [split, signal, hg]
  refine ⟨c * d + productCoeff g e zero, ?_⟩
  ring

end Mollu.EarlyCarryQuotient
