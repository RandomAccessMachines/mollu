import Mollu.FeatureClosure
import Mollu.Parity
import Lean.Data.Json

open Lean Mollu

private def sandwich (seam : Matrix (Fin 2) (Fin 2) (ZMod 31)) : Nat :=
  let left : Matrix (Fin 1) (Fin 2) (ZMod 31) := fun _ i => if i = 0 then 1 else 3
  let right : Matrix (Fin 2) (Fin 1) (ZMod 31) := fun i _ => if i = 0 then 1 else 4
  let head : Matrix (Fin 2) (Fin 2) (ZMod 31) := Matrix.single 0 1 1
  let tail : Matrix (Fin 2) (Fin 2) (ZMod 31) := Matrix.single 1 0 1
  (FeatureClosure.sandwichPhase left right (head * seam * tail)).val

def main : IO Unit := do
  let b : ZMod 97 × ZMod 97 := (7, 11)
  let a : ZMod 97 × ZMod 97 := (3, 5)
  let s : ZMod 97 × ZMod 97 := (2, 4)
  let head := Parity.modulePhase (Parity.coordinates s) (Parity.evenProjection 6 b a)
  let phase := b + Parity.mulPair 6 a s
  let left : Matrix (Fin 1) (Fin 2) (ZMod 31) := fun _ i => if i = 0 then 1 else 3
  let right : Matrix (Fin 2) (Fin 1) (ZMod 31) := fun i _ => if i = 0 then 1 else 4
  let lost := (Parity.mulPair (6 : ZMod 97) (0, 1) (0, 1)).1
  unless head == phase.1 && sandwich 1 == 1 && sandwich (right * left) == 12 do
    throw (IO.userError "batch 002 exact fixture disagrees")
  IO.println (Json.mkObj [
    ("even_phase", toJson head.val), ("odd_phase", toJson phase.2.val),
    ("identity_seam", toJson (sandwich 1)), ("required_seam", toJson (sandwich (right * left))),
    ("lost_even_cross_term", toJson lost.val)
  ]).compress
