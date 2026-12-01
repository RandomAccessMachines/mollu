import Mollu.Phase
import Mathlib.LinearAlgebra.Matrix.Rank

open scoped Matrix

namespace Mollu.CorrectionBasis

variable {R : Type*} [CommRing R]

structure Quadratic (R : Type*) where
  constant : R
  linear : R
  square : R

def multiply (a b : Affine R) : Quadratic R :=
  ⟨a.constant * b.constant, a.constant * b.linear + a.linear * b.constant,
    a.linear * b.linear⟩

def phase (s : R) (c : Quadratic R) : R :=
  c.constant + c.linear * s + c.square * (s * s)

theorem multiply_phase (s : R) (a b : Affine R) :
    phase s (multiply a b) = Affine.phase s a * Affine.phase s b := by
  simp only [phase, multiply, Affine.phase]
  ring

variable {O J K : Type*} [Fintype J] [Fintype K]

def recompose (A : Matrix O K R) (head : O → Affine R) (corrections : K → Affine R)
    (j : O) : Affine R :=
  ⟨(head j).constant + ∑ k, A j k * (corrections k).constant,
    (head j).linear + ∑ k, A j k * (corrections k).linear⟩

theorem recompose_phase (s : R) (A : Matrix O K R) (B : Matrix K J R)
    (v : J → R) (head : O → Affine R) (corrections : K → Affine R)
    (ε : K → R) (switched : ∀ k, Affine.phase s (corrections k) =
      (B *ᵥ v) k * (s * s) + ε k) (j : O) :
    Affine.phase s (recompose A head corrections j) =
      Affine.phase s (head j) + ((A * B) *ᵥ v) j * (s * s) + (A *ᵥ ε) j := by
  calc
    Affine.phase s (recompose A head corrections j) =
        Affine.phase s (head j) + ∑ k, A j k * Affine.phase s (corrections k) := by
          simp only [Affine.phase, recompose, add_mul, mul_add, Finset.sum_mul,
            Finset.sum_add_distrib, mul_assoc]
          abel
    _ = Affine.phase s (head j) + ((A * B) *ᵥ v) j * (s * s) + (A *ᵥ ε) j := by
      rw [← Matrix.mulVec_mulVec]
      simp_rw [switched, mul_add, Finset.sum_add_distrib, ← mul_assoc, ← Finset.sum_mul, add_assoc]
      rfl

theorem width_lower_bound {F : Type*} [Field F] (W : Matrix O J F)
    (A : Matrix O K F) (B : Matrix K J F) (fixed : ∀ v, A *ᵥ (B *ᵥ v) = W *ᵥ v) :
    W.rank ≤ Fintype.card K := by
  have factors : A * B = W := Matrix.ext_iff_mulVec.mpr fun v => by
    rw [← Matrix.mulVec_mulVec, fixed]
  rw [← factors]
  exact (Matrix.rank_mul_le_left A B).trans (Matrix.rank_le_card_width A)

end Mollu.CorrectionBasis
