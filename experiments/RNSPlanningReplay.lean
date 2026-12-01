import Mollu.RNSPlanning
import Lean.Data.Json

open Lean Mollu.RNSPlanning

private structure Case where
  name : String
  costs : List (Array Nat)
  deriving FromJson

private def replay (test : Case) : Except String Json := do
  let some first := test.costs.head? | throw ("empty oracle case: " ++ test.name)
  let size := first.size
  unless test.costs.all (fun row => row.size == size) do
    throw ("inconsistent cost dimension: " ++ test.name)
  let asVector (row : Array Nat) : Cost (Fin size) := fun i => row[i.val]!
  let retained := (prune (test.costs.map asVector)).map List.ofFn
  return Json.mkObj [("name", toJson test.name), ("retained", toJson retained)]

def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "expected a Pareto replay input path")
  let contents ← IO.FS.readFile path
  let cases : List Case ← IO.ofExcept (Json.parse contents >>= fromJson?)
  let reports ← IO.ofExcept (cases.mapM replay)
  IO.println (toJson reports).compress
