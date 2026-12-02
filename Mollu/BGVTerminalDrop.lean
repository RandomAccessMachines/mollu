import Mollu.BGVDecode
import Mathlib.Algebra.Order.Ring.Int
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity

namespace Mollu.BGVTerminalDrop

/-- Two centered limb drops preserve the representatives and the scaled message congruence. -/
theorem two_drop_centered_budget
    (q₀ q₁ q₂ t H R r ρ₁ ρ₂ u₁ u₀ : ℤ)
    (_hq₀ : 0 < q₀) (hq₁ : 1 < q₁) (hq₂ : 1 < q₂) (ht : 0 < t) (hH : 0 ≤ H)
    (hr : |r| ≤ R) (hρ₁ : 2 * |ρ₁| ≤ (1 + H) * (q₁ - 1))
    (hρ₂ : 2 * |ρ₂| ≤ (1 + H) * (q₂ - 1))
    (step₂ : q₂ * u₁ = r - t * ρ₂) (step₁ : q₁ * u₀ = u₁ - t * ρ₁)
    (budget : 2 * R + t * (1 + H) * (q₁ * q₂ - 1) < q₀ * q₁ * q₂) :
    2 * |u₁| < q₀ * q₁ ∧ 2 * |u₀| < q₀ ∧ q₁ * q₂ * u₀ ≡ r [ZMOD t] := by
  have hq₁' : 0 < q₁ := by omega
  have hq₂' : 0 < q₂ := by omega
  have hsum : 0 ≤ t * (1 + H) := by positivity
  have hprod : q₂ - 1 ≤ q₁ * q₂ - 1 := by
    have := mul_le_mul_of_nonneg_right (show 1 ≤ q₁ by omega) hq₂'.le
    simpa using sub_le_sub_right this 1
  have hstep₂ : (2 * |u₁|) * q₂ ≤ 2 * R + t * (1 + H) * (q₂ - 1) := by
    calc
      (2 * |u₁|) * q₂ = 2 * |q₂ * u₁| := by rw [abs_mul, abs_of_pos hq₂']; ring
      _ = 2 * |r - t * ρ₂| := by rw [step₂]
      _ ≤ 2 * (|r| + t * |ρ₂|) := by
        have h := abs_sub_le r 0 (t * ρ₂)
        simp only [sub_zero, zero_sub, abs_neg, abs_mul, abs_of_pos ht] at h
        exact mul_le_mul_of_nonneg_left h (by decide)
      _ ≤ 2 * R + t * (1 + H) * (q₂ - 1) := by
        have := mul_le_mul_of_nonneg_left hρ₂ ht.le
        linarith only [hr, this]
  have b₁ : 2 * |u₁| < q₀ * q₁ :=
    (Int.mul_lt_mul_right hq₂').mp (hstep₂.trans_lt
      ((add_le_add (le_refl (2 * R)) (mul_le_mul_of_nonneg_left hprod hsum)).trans_lt budget))
  have together : q₁ * q₂ * u₀ = r - t * (ρ₂ + q₂ * ρ₁) := by
    calc
      q₁ * q₂ * u₀ = q₂ * (q₁ * u₀) := by ring
      _ = q₂ * u₁ - t * (q₂ * ρ₁) := by rw [step₁]; ring
      _ = r - t * (ρ₂ + q₂ * ρ₁) := by rw [step₂]; ring
  have errors : 2 * |ρ₂ + q₂ * ρ₁| ≤ (1 + H) * (q₁ * q₂ - 1) := by
    calc
      2 * |ρ₂ + q₂ * ρ₁| ≤ 2 * (|ρ₂| + q₂ * |ρ₁|) := by
        apply mul_le_mul_of_nonneg_left _ (by decide)
        simpa only [abs_mul, abs_of_pos hq₂'] using abs_add_le ρ₂ (q₂ * ρ₁)
      _ ≤ (1 + H) * (q₂ - 1) + q₂ * ((1 + H) * (q₁ - 1)) := by
        have := mul_le_mul_of_nonneg_left hρ₁ hq₂'.le
        linarith only [hρ₂, this]
      _ = (1 + H) * (q₁ * q₂ - 1) := by ring
  have positive : 0 < q₁ * q₂ := mul_pos hq₁' hq₂'
  have b₀ : 2 * |u₀| < q₀ := (Int.mul_lt_mul_right positive).mp <| calc
    (2 * |u₀|) * (q₁ * q₂) = 2 * |q₁ * q₂ * u₀| := by rw [abs_mul, abs_of_pos positive]; ring
    _ = 2 * |r - t * (ρ₂ + q₂ * ρ₁)| := by rw [together]
    _ ≤ 2 * (|r| + t * |ρ₂ + q₂ * ρ₁|) := by
      have h := abs_sub_le r 0 (t * (ρ₂ + q₂ * ρ₁))
      simp only [sub_zero, zero_sub, abs_neg, abs_mul, abs_of_pos ht] at h
      exact mul_le_mul_of_nonneg_left h (by decide)
    _ ≤ 2 * R + t * (1 + H) * (q₁ * q₂ - 1) := by
      have := mul_le_mul_of_nonneg_left errors ht.le
      linarith only [hr, this]
    _ < q₀ * (q₁ * q₂) := by simpa only [mul_assoc] using budget
  refine ⟨b₁, b₀, Int.modEq_iff_dvd.mpr ⟨ρ₂ + q₂ * ρ₁, ?_⟩⟩
  rw [together]
  ring

end Mollu.BGVTerminalDrop
