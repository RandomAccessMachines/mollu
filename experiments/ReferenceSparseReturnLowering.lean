import Mollu.SparseReturnLowering

open Mollu.SparseReturnLowering

private def pair (a b : ℤ) (i : Fin 2) : ℤ := if i.val = 0 then a else b

private def u₀ := pair 200 (-31)
private def u₁ := pair 44 (-41)
private def ρ₀ := pair 5 (-5)
private def ρ₁ := pair 5 (-2)
private def s := pair 2 3
private def v := pair (-2) 1
private def e := pair (-5) 6

private def numerator (i : Fin 2) := e i - ρ₀ i - productCoeff ρ₁ s i

private def loweredPhase (i : Fin 2) :=
  (u₀ i - ρ₀ i) / 13 + productCoeff (fun j => (u₁ j - ρ₁ j) / 13) s i

example (i : Fin 2) :
    (13 ∣ numerator i) ∧ (17 ∣ loweredPhase i - (v i + numerator i / 13)) :=
  lower_integer_phase 13 17 u₀ u₁ ρ₀ ρ₁ s v e (by decide)
    (by decide) (by decide) (by decide) i

example :
    ∀ i : Fin 2,
      u₀ i + productCoeff u₁ s i - (13 * v i + e i) = pair 442 0 i ∧
      numerator i = pair (-26) 0 i ∧
      loweredPhase i = pair 30 1 i ∧
      v i + numerator i / 13 = pair (-4) 1 i := by
  decide
