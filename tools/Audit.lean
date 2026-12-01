import Mollu
import Lean

open Lean Elab Command

private def allowed : Array Name :=
  #["propext", "Classical.choice", "Quot.sound"].map String.toName

/-- Audit every project declaration by its originating module, including private lemmas. -/
elab "#audit_mollu" : command => do
  let env ← getEnv
  let mut records : Array (String × Array String) := #[]
  for (name, info) in env.constants.toList do
    if let some index := env.getModuleIdxFor? name then
      let moduleName := env.header.moduleNames[index.toNat]!
      if !("Mollu".toName.isPrefixOf moduleName) then continue
      match info with
      | .axiomInfo _ => throwError "Project axiom {name} in {moduleName}"
      | _ => pure ()
      let deps ← collectAxioms name
      for dep in deps do
        unless allowed.contains dep do
          throwError "Unauthorized axiom {dep} in {name} ({moduleName})"
      if let .thmInfo _ := info then
        records := records.push (name.toString, (deps.map Name.toString).qsort (· < ·))
  if records.isEmpty then
    throwError "No project theorems to audit"
  let sorted := records.qsort (fun lhs rhs => lhs.1 < rhs.1)
  let data := Json.mkObj (sorted.toList.map fun (name, deps) => (name, toJson deps))
  liftIO (IO.println data.pretty)

#audit_mollu
