import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Data.Matrix.Mul
import Mathlib.Data.ZMod.Basic
import Mathlib.Tactic.NoncommRing
import Mathlib.Tactic.Ring

namespace Mollu

/-- An affine decryption phase with coefficients placed to the left of the secret. -/
structure Affine (R : Type*) where
  constant : R
  linear : R

namespace Affine

variable {R : Type*} [Semiring R]

def phase (s : R) (c : Affine R) : R :=
  c.constant + c.linear * s

/-- The ordinary convolution formula for one formal central indeterminate. -/
def convolutionPhase (s : R) (a b : Affine R) : R :=
  a.constant * b.constant
    + (a.constant * b.linear + a.linear * b.constant) * s
    + (a.linear * b.linear) * (s * s)

theorem phase_mul_iff_central (s : R) :
    (∀ a b : Affine R, convolutionPhase s a b = phase s a * phase s b) ↔
    ∀ r : R, s * r = r * s := by
  constructor
  · intro h r
    simpa [convolutionPhase, phase] using (h ⟨0, 1⟩ ⟨r, 0⟩).symm
  · intro h a b
    simp only [convolutionPhase, phase, add_mul, mul_add, mul_assoc]
    rw [h b.constant, ← mul_assoc s b.linear s, h b.linear]
    noncomm_ring

def leftMul (p : R) (c : Affine R) : Affine R :=
  ⟨p * c.constant, p * c.linear⟩

theorem phase_leftMul (s p : R) (c : Affine R) :
    phase s (leftMul p c) = p * phase s c := by
  simp [phase, leftMul, mul_add, mul_assoc]

def rightMul (p : R) (c : Affine R) : Affine R :=
  ⟨c.constant * p, c.linear * p⟩

theorem phase_rightMul_conjugated (s : R) (p : Rˣ) (c : Affine R) :
    phase ((↑(p⁻¹) : R) * s * (↑p : R)) (rightMul (↑p : R) c) =
      phase s c * (↑p : R) := by
  simp only [phase, rightMul, add_mul, mul_assoc]
  rw [← mul_assoc (↑p : R) (↑(p⁻¹) : R) (s * (↑p : R)), Units.mul_inv, one_mul]

def map {S : Type*} [Semiring S] (f : R →+* S) (c : Affine R) : Affine S :=
  ⟨f c.constant, f c.linear⟩

/-- Acting on coefficients transports the decryption key by the same ring map. -/
theorem phase_map {S : Type*} [Semiring S] (f : R →+* S) (s : R) (c : Affine R) :
    phase (f s) (map f c) = f (phase s c) := by
  simp [phase, map]

theorem matrix_noncentral_counterexample :
    ∃ s r : Matrix (Fin 2) (Fin 2) (ZMod 31), s * r ≠ r * s := by
  refine ⟨fun i j => if i = 0 ∧ j = 0 then 1 else 0,
    fun i j => if i = 0 ∧ j = 1 then 1 else 0, ?_⟩
  intro heq
  have entry_eq := congrFun (congrFun heq 0) 1
  have hleft : (∑ k : Fin 2, (if (0 : Fin 2) = 0 ∧ k = 0 then 1 else 0) *
      (if k = 0 ∧ (1 : Fin 2) = 1 then 1 else 0) : ZMod 31) = 1 := by decide
  have hright : (∑ k : Fin 2, (if (0 : Fin 2) = 0 ∧ k = 1 then 1 else 0) *
      (if k = 0 ∧ (1 : Fin 2) = 0 then 1 else 0) : ZMod 31) = 0 := by decide
  simp only [Matrix.mul_apply] at entry_eq
  exact (by decide : (1 : ZMod 31) ≠ 0) (hleft.symm.trans (entry_eq.trans hright))

end Affine

namespace KeySwitch

open Affine

variable {R I : Type*} [Semiring R] [Fintype I]

def switch (c : Affine R) (digits : I → R) (rows : I → Affine R) : Affine R :=
  ⟨c.constant + ∑ i, digits i * (rows i).constant, ∑ i, digits i * (rows i).linear⟩

theorem phase_switch (source target : R) (c : Affine R) (digits gadget errors : I → R)
    (rows : I → Affine R) (expand : ∑ i, digits i * gadget i = c.linear)
    (row_phase : ∀ i, phase target (rows i) = gadget i * source + errors i) :
    phase target (switch c digits rows) = phase source c + ∑ i, digits i * errors i := by
  calc
    phase target (switch c digits rows) =
        c.constant + ∑ i, digits i * phase target (rows i) := by
      simp [phase, switch, Finset.sum_mul, Finset.sum_add_distrib,
        mul_add, mul_assoc, add_assoc]
    _ = c.constant + (∑ i, digits i * gadget i) * source + ∑ i, digits i * errors i := by
      simp [row_phase, mul_add, Finset.sum_add_distrib, Finset.sum_mul, mul_assoc, add_assoc]
    _ = _ := by rw [expand]; rfl

end KeySwitch

namespace MaskReuse

variable {R : Type*} [CommRing R]

def row (a s power t e : R) : R :=
  -(a * s) + power * t + e

theorem difference (a s base t e₀ e₁ : R) :
    row a s base t e₁ - row a s 1 t e₀ = (base - 1) * t + e₁ - e₀ := by
  unfold row
  ring

theorem unique_bounded_digit (d E z t u e f : ℤ)
    (gap : 4 * E < d) (he : -2 * E ≤ e ∧ e ≤ 2 * E) (hf : -2 * E ≤ f ∧ f ≤ 2 * E)
    (ht : d * t + e = z) (hu : d * u + f = z) : t = u := by
  have hd : 0 < d := by omega
  rcases lt_trichotomy t u with h | h | h
  · have hp := mul_le_mul_of_nonneg_left (show t + 1 ≤ u by omega) (le_of_lt hd)
    rw [mul_add, mul_one] at hp
    omega
  · exact h
  · have hp := mul_le_mul_of_nonneg_left (show u + 1 ≤ t by omega) (le_of_lt hd)
    rw [mul_add, mul_one] at hp
    omega

/-- The representative of an integer modulo q in the half-open centered interval. -/
def centered (q z : ℤ) : ℤ :=
  (z + q / 2) % q - q / 2

theorem centered_exact (q z : ℤ) (hz : -q < 2 * z ∧ 2 * z < q) : centered q z = z := by
  unfold centered
  rw [Int.emod_eq_of_lt (by omega) (by omega)]
  omega

theorem centered_bounded_digit (q d M E t e : ℤ)
    (hd : 0 ≤ d) (hM : -M ≤ t ∧ t ≤ M) (hE : -2 * E ≤ e ∧ e ≤ 2 * E)
    (odd : q % 2 = 1) (hq : 2 * (d * M + 2 * E) < q) :
    centered q (d * t + e) = d * t + e := by
  have lo := mul_le_mul_of_nonneg_left hM.1 hd
  have hi := mul_le_mul_of_nonneg_left hM.2 hd
  rw [mul_neg] at lo
  apply centered_exact q _
  omega

/-- Rounding the lifted difference recovers the coefficient without trying candidates. -/
theorem round_bounded_digit (d E t e : ℤ)
    (gap : 4 * E < d) (he : -2 * E ≤ e ∧ e ≤ 2 * E) :
    (d * t + e + d / 2) / d = t := by
  have hd : d ≠ 0 := by omega
  have hzero : (e + d / 2) / d = 0 :=
    Int.ediv_eq_zero_of_lt (by omega) (by omega)
  calc
    (d * t + e + d / 2) / d = (e + d / 2 + t * d) / d := by congr 1; ring
    _ = t := by rw [Int.add_mul_ediv_right _ _ hd, hzero, zero_add]

end MaskReuse

end Mollu
