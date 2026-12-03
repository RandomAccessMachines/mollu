import Mollu.FoldSupport
import Mathlib.Data.Fin.VecNotation
import Mathlib.Data.ZMod.Basic

open Mollu.FoldSupport

private def featureShifts : Fin 4 → ZMod 64 := ![1, 2, 4, 16]

-- The four-key B252 composition uses multiplicities (1, 1, 3, 3).
set_option maxRecDepth 4096 in
example : support featureShifts [0, 1, 2, 2, 2, 3, 3, 3] = Finset.univ := by
  decide

example : (support featureShifts [0, 1, 2, 2, 2, 3, 3, 3]).card ≤ 64 := by
  exact support_card_le featureShifts [0, 1, 2, 2, 2, 3, 3, 3] |>.trans (by decide)
