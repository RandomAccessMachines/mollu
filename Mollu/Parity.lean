import Mollu.Phase
import Mathlib.Algebra.BigOperators.Fin

namespace Mollu.Parity

variable {R : Type*} [CommRing R]

/-- Even and odd limbs in the basis (1,X), with the relation X²=y. -/
def mulPair (y : R) (a s : R × R) : R × R :=
  (a.1 * s.1 + (a.2 * s.2) * y, a.1 * s.2 + a.2 * s.1)

structure ModuleSample (I R : Type*) where
  constant : R
  mask : I → R

def modulePhase {I : Type*} [Fintype I] (s : I → R) (c : ModuleSample I R) : R :=
  c.constant + ∑ i, c.mask i * s i

def coordinates (s : R × R) (i : Fin 2) : R :=
  if i = 0 then s.1 else s.2

def evenProjection (y : R) (b a : R × R) : ModuleSample (Fin 2) R :=
  ⟨b.1, coordinates (a.1, a.2 * y)⟩

theorem even_phase (y : R) (b a s : R × R) :
    modulePhase (coordinates s) (evenProjection y b a) = (b + mulPair y a s).1 := by
  simp [modulePhase, evenProjection, coordinates, mulPair, Fin.sum_univ_two]
  ring

/-- A public operator acts on the even phase alone exactly when its odd limb vanishes. -/
theorem head_action_iff (y : Rˣ) (weight : R × R) :
    (∀ x : R × R, (mulPair (y : R) weight x).1 = weight.1 * x.1) ↔ weight.2 = 0 := by
  constructor
  · intro h
    have zero_product : weight.2 * (y : R) = 0 := by
      simpa [mulPair] using h (0, 1)
    calc
      weight.2 = (weight.2 * (y : R)) * (↑(y⁻¹) : R) := by simp [mul_assoc]
      _ = 0 := by rw [zero_product, zero_mul]
  · intro h x
    simp [mulPair, h]

variable {I J : Type*} [Fintype I] [Fintype J]

def switch (c : ModuleSample I R) (digits : I → J → R) (rows : I → J → Affine R) : Affine R :=
  ⟨c.constant + ∑ i, ∑ j, digits i j * (rows i j).constant,
    ∑ i, ∑ j, digits i j * (rows i j).linear⟩

theorem switch_phase (source : I → R) (target : R) (c : ModuleSample I R)
    (digits : I → J → R) (gadget : J → R) (rows : I → J → Affine R) (errors : I → J → R)
    (expand : ∀ i, ∑ j, digits i j * gadget j = c.mask i)
    (row_phase : ∀ i j, Affine.phase target (rows i j) = gadget j * source i + errors i j) :
    Affine.phase target (switch c digits rows) =
      modulePhase source c + ∑ i, ∑ j, digits i j * errors i j := by
  calc
    Affine.phase target (switch c digits rows) =
        c.constant + ∑ i, ∑ j, digits i j * Affine.phase target (rows i j) := by
      simp [Affine.phase, switch, mul_add, mul_assoc, Finset.sum_mul,
        Finset.sum_add_distrib, add_assoc]
    _ = modulePhase source c + ∑ i, ∑ j, digits i j * errors i j := by
      simp_rw [row_phase, mul_add, Finset.sum_add_distrib, ← mul_assoc, ← Finset.sum_mul,
        expand, modulePhase, add_assoc]

end Mollu.Parity
