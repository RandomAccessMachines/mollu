import Mollu.FeaturePanels
import Mathlib.Algebra.Ring.Nat
import Mathlib.Logic.Equiv.Fin.Basic

open Mollu.FeaturePanels

-- Rotate the last slot of a 32×32×8 panel across the physical wrap.
example : (slot 32 32 31 31 7 + 3 * (32 * 32)) % (32 * 32 * 8) = slot 32 32 31 31 2 :=
  head_rotation 32 32 8 31 31 7 3 (by decide) (by decide) (by decide)

example : slot 32 32 31 31 2 = 3071 := by decide

-- The last physical slot wraps across both the feature and head axes.
example : ((slot 32 64 31 63 3 + 32) % 8192) % 2048 = 31 := by
  have rotated := feature_rotation_mod_head_block 32 64 4 31 63 3 1 (by decide) (by decide)
  exact rotated

private def layout : Fin 2 × Fin 32 ≃ Fin 64 := finProdFinEquiv
private def gate (q : Fin 32) (h : Fin 8) : ℕ := q.val + h.val
private def difference (_ : Fin 32) (f : Fin 64) (_ : Fin 8) : ℕ := f.val + 1
private def mean (_ : Fin 32) (_ : Fin 64) (h : Fin 8) : ℕ := h.val

example (start : Fin 8) : panelFold layout gate difference mean 31 (1, 2) start = 9688 := by
  rw [panel_fold_eq_ideal]
  decide
