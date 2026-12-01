import Mollu
import Lean.Data.Json

open Lean
open Mollu

private abbrev Slots := ZMod 16
private abbrev Word := ZMod 31

private def a : Diagonal.Table Slots Word := fun k i =>
  if [5, 6, 9, 10].contains k.val then (1 + (i.val + k.val) % 7 : ℕ) else 0

private def t : Diagonal.Table Slots Word := fun k i =>
  if [0, 4].contains k.val then (2 + (3 * i.val + k.val) % 9 : ℕ) else 0

private def x (i : Slots) : Word := (i.val * i.val + 3 * i.val + 4 : ℕ)

private def baby (k : Slots) : Slots := (k.val % 4 : ℕ)

private def giant (k : Slots) : Slots := k - baby k

private def slotsToNats (xs : Slots → Word) : List ℕ :=
  (List.range 16).map fun i => (xs i).val

private def catalog : List Precision.Mode := [⟨8, 4, 5⟩, ⟨2, 4, 9⟩, ⟨1, 6, 12⟩]

private def requests : List Precision.Request :=
  [⟨⟨1, 2⟩, 3, 15, 4⟩, ⟨⟨3, 2⟩, 3, 17, 4⟩, ⟨⟨0, 2⟩, 999, 2, 6⟩, ⟨⟨2, 1⟩, 3, 6, 4⟩]

private def contraction : List ℕ :=
  let left : Matrix (Fin 2) (Fin 3) Word := fun i j => (i.val + 2 * j.val + 1 : ℕ)
  let reciprocal : Matrix (Fin 1) (Fin 3) Word := fun _ j => (j.val + 2 : ℕ)
  let out := Tensor.constantCoeff left reciprocal
  [(out 0 0).val, (out 1 0).val]

def main : IO Unit := do
  let fused := slotsToNats (Diagonal.apply (Diagonal.compose a t) x)
  let sequential := slotsToNats (Diagonal.apply a (Diagonal.apply t x))
  let rebased := slotsToNats (Diagonal.grouped a x (fun k => baby k - 1) (fun k => giant k + 1))
  let direct := slotsToNats (Diagonal.apply a x)
  let costs := requests.map fun request => (Precision.select request catalog).map (·.cost)
  unless fused == sequential && rebased == direct && contraction == [0, 9] &&
      costs == [some 5, some 9, some 12, none] do
    throw (IO.userError "exact research fixture failed")
  IO.println (Json.mkObj [
    ("fused_vector", toJson fused), ("rebased_vector", toJson rebased),
    ("precision_costs", toJson costs), ("matrix_contraction", toJson contraction)
  ]).compress
