import Mathlib.Data.Int.Basic
import Mathlib.Data.Set.Function
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.RepeatedDrop

/-- Nearest rounding with the specified shifted Euclidean quotient. -/
def rounded (d x : ℤ) : ℤ := (x + (d * d) / 2) / (d * d)

/-- A fixed input residue has ordered rounded lifts whose pairwise differences lie in (0,M). -/
theorem quotient_gap (d M c i j : ℤ)
    (hd : 2 ≤ d) (hM : d ≤ M) (hi : 0 ≤ i) (hij : i < j) (hj : j < d) :
    0 < rounded d (c + j * (d * M)) - rounded d (c + i * (d * M)) ∧
      rounded d (c + j * (d * M)) - rounded d (c + i * (d * M)) < M := by
  let den := d * d
  let step := d * M
  let a := c + i * step + den / 2
  let b := c + j * step + den / 2
  have hd0 : 0 < d := by omega
  have hden : 0 < den := mul_pos hd0 hd0
  have hstep : 0 ≤ step := mul_nonneg hd0.le (hd0.le.trans hM)
  have hdiff : b - a = (j - i) * step := by dsimp [a, b]; ring
  have hmin : den ≤ (j - i) * step := by
    calc
      den ≤ step := mul_le_mul_of_nonneg_left hM hd0.le
      _ = 1 * step := (one_mul step).symm
      _ ≤ (j - i) * step := mul_le_mul_of_nonneg_right (by omega) hstep
  have hmax : (j - i) * step ≤ (M - 1) * den := by
    calc
      _ ≤ (d - 1) * step := mul_le_mul_of_nonneg_right (by omega) hstep
      _ ≤ (M - 1) * den := by
        have slack : 0 ≤ d * (M - d) := mul_nonneg hd0.le (sub_nonneg.mpr hM)
        dsimp [den, step]
        nlinarith only [slack]
  have lower : a / den + 1 ≤ b / den := by
    have h : a + 1 * den ≤ b := by rw [one_mul]; omega
    have hq := Int.ediv_le_ediv hden h
    rwa [Int.add_mul_ediv_right _ _ hden.ne'] at hq
  have upper : b / den ≤ a / den + (M - 1) := by
    have h : b ≤ a + (M - 1) * den := by omega
    have hq := Int.ediv_le_ediv hden h
    rwa [Int.add_mul_ediv_right _ _ hden.ne'] at hq
  change 0 < b / den - a / den ∧ b / den - a / den < M
  omega

private theorem different_residues {a b M : ℤ} (gap : 0 < b - a ∧ b - a < M) :
    a % M ≠ b % M := by
  intro equal
  have zero : (b - a) % M = 0 := by rw [Int.sub_emod, equal, sub_self, Int.zero_emod]
  rw [Int.emod_eq_of_lt gap.1.le gap.2] at zero
  omega

/-- All lift indices give different residues after rounding. -/
theorem residue_injective (d M c : ℤ) (hd : 2 ≤ d) (hM : d ≤ M) :
    Set.InjOn (fun j : ℤ => rounded d (c + j * (d * M)) % M) (Set.Ico 0 d) := by
  intro i hi j hj equal
  have hi' : 0 ≤ i ∧ i < d := hi
  have hj' : 0 ≤ j ∧ j < d := hj
  rcases lt_trichotomy i j with h | h | h
  · exact False.elim (different_residues (quotient_gap d M c i j hd hM hi'.1 h hj'.2) equal)
  · exact h
  · exact False.elim (different_residues (quotient_gap d M c j i hd hM hj'.1 h hi'.2) equal.symm)

/-- The ordinary residue and lift index suffice on the complete nonnegative lift domain. -/
theorem complete_lift_decomposition (d M x : ℤ)
    (hd : 2 ≤ d) (hM : d ≤ M) (hx : 0 ≤ x) (hx' : x < d * (d * M)) :
    let c := x % (d * M)
    let j := x / (d * M)
    0 ≤ c ∧ c < d * M ∧ 0 ≤ j ∧ j < d ∧ x = c + j * (d * M) := by
  have hd0 : 0 < d := by omega
  have hstep : 0 < d * M := mul_pos hd0 (hd0.trans_le hM)
  exact ⟨Int.emod_nonneg _ hstep.ne', Int.emod_lt_of_pos _ hstep,
    Int.ediv_nonneg hx hstep.le, (Int.ediv_lt_iff_lt_mul hstep).mpr hx',
    (Int.emod_add_ediv_mul x (d * M)).symm⟩

end Mollu.RepeatedDrop
