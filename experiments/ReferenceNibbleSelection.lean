import Mollu.NibbleSelection
import Mathlib.Algebra.Ring.Nat
import Mathlib.Data.Fintype.Basic

open Mollu.NibbleSelection
open scoped BigOperators

private def entries (a : Fin 2) (b : Fin 3) (k : Fin 2) : ℕ :=
  11 * a.val + 3 * b.val + (a.val + 1) * k.val + 2 * b.val * k.val

private def weights (k : Fin 2) : ℕ := if k = 0 then 2 else 5

example :
    (∑ a : Fin 2, ∑ b : Fin 3, (if a = 1 then 1 else 0) * (if b = 2 then 1 else 0) *
      entries a b 1) = 23 := by
  rw [select_coefficients]
  decide

-- Changing only the high selector changes the weighted read from 149 to 67.
example :
    (∑ k, (∑ a : Fin 2, ∑ b : Fin 3, (if a = 1 then 1 else 0) *
      (if b = 2 then 1 else 0) * entries a b k) * weights k) = 149 ∧
    (∑ a : Fin 2, ∑ b : Fin 3, (if a = 0 then 1 else 0) * (if b = 2 then 1 else 0) *
      (∑ k, entries a b k * weights k)) = 67 := by
  constructor
  · simp only [select_coefficients]
    decide
  · rw [← contract_selection entries (fun a => if a = 0 then 1 else 0)
      (fun b => if b = 2 then 1 else 0) weights]
    simp only [select_coefficients]
    decide
