import Mollu.CoefficientHeadFold
import Mathlib.Data.Fin.VecNotation

open Mollu.CoefficientHeadFold Mollu.SparseReturnLowering

-- The final feature selects the reversed-head dot product.
example : productCoeff (gainPolynomial ![3, 5]) ![2, 7, 11, 13]
    (outputIndex (heads := 2) (features := 2) (by decide) 1) = 94 := by decide

-- The adjacent wrapped coefficient is deliberately outside the output layout.
example : productCoeff (gainPolynomial (heads := 2) (features := 2) ![3, 5])
    ![2, 7, 11, 13] 0 = -59 := by decide

private def body : Fin 4 → ℤ := ![-8, -16, -8, 0]
private def squareMask : Fin 4 → ℤ := ![8, 0, 0, 0]
private def secret : Fin 4 → ℤ := ![1, 1, 0, 0]

-- A zero incoming phase has a nonzero rounding error from the quadratic row.
example : quadraticPhaseCoeff body 0 squareMask secret 1 = 0 ∧
    quadraticPhaseCoeff (lowerCentered 17 body) (lowerCentered 17 0)
      (lowerCentered 17 squareMask) secret 1 = -1 := by
  decide
