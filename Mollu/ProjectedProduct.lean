import Mollu.Parity
import Mathlib.Algebra.BigOperators.Fin

namespace Mollu.ProjectedProduct

open Mollu.Parity

variable {R : Type*} [CommRing R]

def quadraticPhase (y : R) (b a c s : R × R) : R × R :=
  b + mulPair y a s + mulPair y c (mulPair y s s)

/-- Degree-two product under the quadratic extension's multiplication. -/
theorem product_phase (y : R) (b a d e s : R × R) :
    quadraticPhase y (mulPair y b d) (mulPair y b e + mulPair y a d) (mulPair y a e) s =
      mulPair y (b + mulPair y a s) (d + mulPair y e s) := by
  ext <;> simp [quadraticPhase, mulPair] <;> ring

def features (y : R) (s : R × R) : Fin 4 → R :=
  ![s.1, s.2, s.1 ^ 2 + y * s.2 ^ 2, 2 * s.1 * s.2]

def projected (y : R) (b a c : R × R) : ModuleSample (Fin 4) R :=
  ⟨b.1, ![a.1, y * a.2, c.1, y * c.2]⟩

/-- The odd limb of the quadratic coefficient couples to the mixed secret term. -/
theorem quadratic_head_phase (y : R) (b a c s : R × R) :
    modulePhase (features y s) (projected y b a c) = (quadraticPhase y b a c s).1 := by
  simp [modulePhase, features, projected, quadraticPhase, mulPair, Fin.sum_univ_succ]
  ring

variable {J : Type*} [Fintype J]

/-- One forward switch handles the four feature channels of a degree-two product. -/
theorem single_hop_phase (y : R) (b a c s : R × R) (target : R)
    (digits errors : Fin 4 → J → R) (gadget : J → R) (rows : Fin 4 → J → Affine R)
    (expand : ∀ i, ∑ j, digits i j * gadget j = (projected y b a c).mask i)
    (row_phase : ∀ i j, Affine.phase target (rows i j) = gadget j * features y s i + errors i j) :
    Affine.phase target (switch (projected y b a c) digits rows) =
      (quadraticPhase y b a c s).1 + ∑ i, ∑ j, digits i j * errors i j := by
  rw [switch_phase (features y s) target _ digits gadget rows errors expand row_phase,
    quadratic_head_phase]

end Mollu.ProjectedProduct
