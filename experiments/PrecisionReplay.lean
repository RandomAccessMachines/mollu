import Mollu.Precision
import Lean.Data.Json

open Lean Mollu.Precision

private structure Entry where
  name : String
  errorUnits : Nat
  level : Nat
  medianNs : Nat
  deriving FromJson

private structure CalibrationCase where
  name : String
  errorBudget : Nat
  minLevel : Nat
  modes : List Entry
  deriving FromJson

private def Entry.asMode (entry : Entry) : Mode :=
  ⟨entry.errorUnits, entry.level, entry.medianNs⟩

private def replay (input : CalibrationCase) : Json :=
  -- The complete projected output error is already in the input unit.
  let request : Request := ⟨⟨1, 0⟩, 0, input.errorBudget, input.minLevel⟩
  let selected := (select request (input.modes.map Entry.asMode)).bind fun mode =>
    (input.modes.find? fun entry => entry.asMode == mode).map (·.name)
  Json.mkObj [("case", toJson input.name), ("selected", toJson selected)]

def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "expected a calibration cases path")
  let contents ← IO.FS.readFile path
  let cases : List CalibrationCase ← IO.ofExcept (Json.parse contents >>= fromJson?)
  IO.println (toJson (cases.map replay)).compress
