import Mollu.BranchProjection
import Mathlib.Data.ZMod.Basic

open Mollu.BranchProjection

-- Z/17[Y]/(Y²+1) splits by evaluation at Y = 4 and Y = -4.
-- The integer coefficient root 3+3Y has values 15 and 8.
example : ((15, 8) : ZMod 17 × ZMod 17) ^ 2 = (4, 13) := by decide

example : squareCoeffOne (![3] : Fin 1 → ℤ) ![3] = 18 := by decide

example : 17 - 1 ≤ ∑ i : Fin 1, ((![3] i : ℤ) ^ 2 + (![3] i : ℤ) ^ 2) := by
  exact square_root_energy 17 (by decide) ![3] ![3] (by decide)

example : project (1 : ZMod 5) (4, 1) = project 1 (0, 0) := by decide

example : project (1 : ZMod 5) (flip (4, 1)) ≠ project 1 (flip (0, 0)) := by decide
