import Mollu.Phase

namespace Mollu.ShiftedSquare

/-- The quadratic coordinate alone determines the realized relin correction. -/
def correctedSquare {R : Type*} [CommRing R] (c : Affine R)
    (correction : R → Affine R) : Affine R :=
  let r := correction (c.linear ^ 2)
  ⟨c.constant ^ 2 + r.constant, 2 * c.constant * c.linear + r.linear⟩

/-- One corrected square serves all shifts made by adding to the body. -/
theorem reuse_corrected_square {R : Type*} [CommRing R] (c : Affine R) (k : R)
    (correction : R → Affine R) :
    correctedSquare ⟨c.constant + k, c.linear⟩ correction =
      ⟨(correctedSquare c correction).constant + 2 * k * c.constant + k ^ 2,
        (correctedSquare c correction).linear + 2 * k * c.linear⟩ := by
  simp only [correctedSquare, Affine.mk.injEq]
  constructor <;> ring

end Mollu.ShiftedSquare
