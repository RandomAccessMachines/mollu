import Mathlib.Algebra.Group.Hom.Defs
import Mathlib.Algebra.Order.Ring.Int
import Mathlib.Algebra.Ring.Units
import Mathlib.Tactic.Abel
import Mathlib.Tactic.Ring

namespace Mollu.TraceExact

/-- Two strict centered lifts of one residue coincide. -/
theorem centered_representative_unique (p a b : ℤ) (pos : 0 < p)
    (a_lower : -p < 2 * a) (a_upper : 2 * a < p)
    (b_lower : -p < 2 * b) (b_upper : 2 * b < p) (same : p ∣ a - b) : a = b := by
  have lo : -p < a - b := by omega
  have hi : a - b < p := by omega
  obtain ⟨k, hk⟩ := same
  have zero : k = 0 := by
    by_contra hn
    rcases lt_trichotomy k 0 with lt | eq | gt
    · have le : k ≤ -1 := by omega
      have prod := mul_le_mul_of_nonneg_left le (le_of_lt pos)
      simp at prod
      omega
    · contradiction
    · have le : 1 ≤ k := by omega
      have prod := mul_le_mul_of_nonneg_left le (le_of_lt pos)
      simp at prod
      omega
  rw [zero, mul_zero] at hk
  omega

/-- Phase identity for centered component lowering in the retained base. -/
theorem lower_phase {R : Type*} [CommRing R] (p : Rˣ)
    (u₀ u₁ ρ₀ ρ₁ s v e : R) (phase : u₀ + u₁ * s = (p : R) * v + e) :
    (↑p⁻¹ : R) * (u₀ - ρ₀) + (↑p⁻¹ : R) * (u₁ - ρ₁) * s =
      v + (↑p⁻¹ : R) * (e - ρ₀ - ρ₁ * s) := by
  calc
    _ = (↑p⁻¹ : R) * ((u₀ + u₁ * s) - ρ₀ - ρ₁ * s) := by ring
    _ = ((↑p⁻¹ : R) * ↑p) * v + (↑p⁻¹ : R) * (e - ρ₀ - ρ₁ * s) := by
      rw [phase]
      ring
    _ = _ := by simp

/-- The next Trace residual from the actual switched-and-permuted phase. -/
theorem propagate_step {R : Type*} [AddCommGroup R] (σ : R →+ R)
    (v u switched ε : R) (localPhase : switched = σ v + ε) :
    (v + switched) - (u + σ u) = (v - u) + σ (v - u) + ε := by
  rw [localPhase, map_sub]
  abel

end Mollu.TraceExact
