import Mollu.Parity

namespace Mollu.PairedDigitHorner

open Mollu.Parity (mulPair)

/-- A paired odd/even Horner tile retains its even result under a subsequent even weight. -/
theorem paired_horner_even {R : Type*} [CommRing R] (y : Rˣ) (a₂ a₃ scale gap weight : R) :
    (mulPair (y : R) (weight, 0) (mulPair (y : R) (a₂, a₃) (scale, gap * (↑(y⁻¹) : R)))).1 =
      weight * (scale * a₂ + gap * a₃) := by
  simp only [mulPair, zero_mul, add_zero]
  rw [show (a₃ * (gap * (↑(y⁻¹) : R))) * (y : R) =
      a₃ * gap * ((↑(y⁻¹) : R) * (y : R)) by ring]
  simp [mul_comm]

end Mollu.PairedDigitHorner
