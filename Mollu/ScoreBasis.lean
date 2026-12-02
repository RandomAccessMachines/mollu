import Mathlib.Data.Int.ModEq
import Lean.Elab.Tactic.Omega

namespace Mollu.ScoreBasis

/-- Select the representative of a residue in the interval anchored at `lower`. -/
def liftResidue (modulus lower residue : ℤ) : ℤ :=
  lower + (residue - lower) % modulus

/-- A congruent residue recovers a word in the declared half-open interval. -/
theorem liftResidue_of_bounds (modulus lower residue value : ℤ)
    (lowerBound : lower ≤ value) (upperBound : value < lower + modulus)
    (congruent : residue % modulus = value % modulus) :
    liftResidue modulus lower residue = value := by
  have shifted : (residue - lower) % modulus = (value - lower) % modulus :=
    Int.ModEq.sub_right lower congruent
  unfold liftResidue
  rw [shifted, Int.emod_eq_of_lt (by omega : 0 ≤ value - lower)
    (by omega : value - lower < modulus)]
  omega

/-- Reconstruct the omitted score from the total and the retained exact scores. -/
def recoverLast (modulus lower : ℤ) (known : List ℤ) (totalResidue : ℤ) : ℤ :=
  liftResidue modulus lower totalResidue - known.sum

/-- The interval premise constrains the total and permits any omitted score. -/
theorem recoverLast_of_total (modulus lower : ℤ) (known : List ℤ) (totalResidue omitted : ℤ)
    (lowerBound : lower ≤ known.sum + omitted)
    (upperBound : known.sum + omitted < lower + modulus)
    (congruent : totalResidue % modulus = (known.sum + omitted) % modulus) :
    recoverLast modulus lower known totalResidue = omitted := by
  unfold recoverLast
  rw [liftResidue_of_bounds modulus lower totalResidue (known.sum + omitted)
    lowerBound upperBound congruent]
  omega

example : recoverLast 7 20 [10, -7] 1 = 19 :=
  recoverLast_of_total 7 20 [10, -7] 1 19 (by decide) (by decide) (by decide)

end Mollu.ScoreBasis
