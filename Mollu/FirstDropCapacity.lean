import Mathlib.Analysis.Complex.Norm
import Mathlib.Data.Finset.Max
import Mathlib.Data.Fintype.Card
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.FirstDropCapacity

/-- A nearest integer division of the publicly scaled, shifted square. -/
def roundedSquare (gain divisor bias x : ℤ) : ℤ :=
  (gain * (2 * x ^ 2 - bias) + divisor / 2) / divisor

private theorem quotient_diameter (a b d bound : ℤ)
    (hd : 0 < d) (hgap : |a - b| ≤ bound) :
    |a / d - b / d| ≤ bound / d + 1 := by
  have width : bound < (bound / d + 1) * d :=
    (Int.ediv_lt_iff_lt_mul hd).mp (by omega)
  have gap := abs_le.mp hgap
  have le₁ : a / d ≤ (b + (bound / d + 1) * d) / d :=
    Int.ediv_le_ediv hd (by omega)
  have le₂ : b / d ≤ (a + (bound / d + 1) * d) / d :=
    Int.ediv_le_ediv hd (by omega)
  rw [Int.add_mul_ediv_right _ _ hd.ne'] at le₁ le₂
  exact abs_le.mpr ⟨by omega, by omega⟩

/-- A small input diameter and bounded magnitude limit the first stored word. -/
theorem rounded_square_diameter
    (gain divisor bias H D x y : ℤ)
    (hd : 0 < divisor) (hg : 0 ≤ gain)
    (hx : |x| ≤ H) (hy : |y| ≤ H) (hxy : |x - y| ≤ D) :
    |roundedSquare gain divisor bias x - roundedSquare gain divisor bias y| ≤
      (4 * gain * H * D) / divisor + 1 := by
  unfold roundedSquare
  apply quotient_diameter _ _ _ _ hd
  have hs : |x + y| ≤ 2 * H := by
    have h := (abs_add_le x y).trans (add_le_add hx hy)
    omega
  have hgain : 0 ≤ 2 * gain := by omega
  have hd₀ : 0 ≤ D := (abs_nonneg _).trans hxy
  rw [show (gain * (2 * x ^ 2 - bias) + divisor / 2) -
      (gain * (2 * y ^ 2 - bias) + divisor / 2) =
      (2 * gain) * ((x-y) * (x+y)) by ring]
  calc
    |(2 * gain) * ((x-y) * (x+y))| = (2 * gain) * (|x-y| * |x+y|) := by
      rw [abs_mul, abs_of_nonneg hgain, abs_mul]
    _ ≤ (2 * gain) * (D * (2 * H)) :=
      mul_le_mul_of_nonneg_left (mul_le_mul hxy hs (abs_nonneg _) hd₀) hgain
    _ = 4 * gain * H * D := by ring

/-- Separated outputs cannot be decoded from an integer alphabet with too few words. -/
theorem separated_decoder_capacity {n : ℕ}
    (word : Fin n → ℤ) (target : Fin n → ℂ) (decode : ℤ → ℂ)
    (span : ℕ) (tolerance : ℝ)
    (separated : ∀ i j, i ≠ j → 2 * tolerance < ‖target i - target j‖)
    (diameter : ∀ i j, |word i - word j| ≤ (span : ℤ))
    (tooSmall : span + 1 < n) :
    ∃ i, tolerance < ‖decode (word i) - target i‖ := by
  classical
  by_contra! correct
  have injective : Function.Injective word := by
    intro i j same
    by_contra different
    have near : ‖target i - target j‖ ≤ 2 * tolerance := calc
      ‖target i - target j‖ =
          ‖(target i - decode (word i)) + (decode (word j) - target j)‖ := by
        rw [same]
        congr 1
        ring
      _ ≤ ‖target i - decode (word i)‖ + ‖decode (word j) - target j‖ :=
        norm_add_le _ _
      _ ≤ 2 * tolerance := by
        rw [norm_sub_rev (target i) (decode (word i))]
        linarith [correct i, correct j]
    exact (not_lt_of_ge near) (separated _ _ different)
  let values := Finset.univ.image word
  have member i : word i ∈ values := Finset.mem_image.mpr ⟨i, Finset.mem_univ i, rfl⟩
  have nonempty : values.Nonempty := ⟨_, member ⟨0, by omega⟩⟩
  let least := values.min' nonempty
  obtain ⟨j, _, hj⟩ := Finset.mem_image.mp (Finset.min'_mem values nonempty)
  have nonnegative i : 0 ≤ word i - least := sub_nonneg.mpr (Finset.min'_le _ _ (member i))
  have small i : word i - least ≤ (span : ℤ) := by
    change word j = least at hj
    rw [← hj]
    exact (abs_le.mp (diameter i j)).2
  let reduced (i : Fin n) : Fin (span + 1) :=
    ⟨(word i - least).toNat, by have := small i; omega⟩
  have reduced_injective : Function.Injective reduced := by
    intro i k equal
    have h := congrArg Fin.val equal
    change (word i - least).toNat = (word k - least).toNat at h
    apply injective
    have hi := nonnegative i
    have hk := nonnegative k
    omega
  have card : n ≤ span + 1 := by
    simpa using Fintype.card_le_of_injective reduced reduced_injective
  omega

end Mollu.FirstDropCapacity
