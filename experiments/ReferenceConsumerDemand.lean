import Mollu.ConsumerDemand
import Lean.Data.Json

open Lean Mollu.ConsumerDemand

private def nativeBytes (n count : Nat) : Nat := 16 * n * count * (count + 1)

-- Family 0 uses P0. Family 1 is separate realized two-P grouped material.
private def bytes (family count : Nat) : Nat :=
  if family = 0 then nativeBytes 32768 count
  else if count = 0 then 0 else 133 * 2 ^ 20

private def suffix : Finset (Nat × Nat) := {(0, 15)}
private def native : Finset (Nat × Nat) := insert (0, 17) suffix
private def grouped : Finset (Nat × Nat) := insert (1, 17) suffix

example : required suffix 1 = 0 ∧ required native 0 = 17 ∧ required grouped 0 = 15 := by
  decide

example : ¬ Satisfies native (required suffix) :=
  fun h => by
    have bound := (required_le_iff native (required suffix)).mpr h 0
    exact (by decide : ¬required native 0 ≤ required suffix 0) bound

example :
    storage {0, 1} bytes (required native) - storage {0, 1} bytes (required suffix) = 33 * 2 ^ 20 ∧
    storage {0, 1} bytes (required grouped) - storage {0, 1} bytes (required native) = 100 * 2 ^ 20 := by
  decide

private structure ReplayInput where
  family_ids : Array String
  storage_bytes_by_count : Array (Array Nat)
  fixed_uses : List (Nat × Nat)
  trace_choices : Array (Array (Nat × Nat))
  deriving FromJson

private def ReplayInput.price (input : ReplayInput) (family count : Nat) : Nat :=
  let curve := input.storage_bytes_by_count[family]!
  curve[min count (curve.size - 1)]!

private def ReplayInput.limit (input : ReplayInput) (family : Nat) : Nat :=
  input.storage_bytes_by_count[family]!.size - 1

private def validCurve (curve : Array Nat) : Bool :=
  curve.size > 1 && curve[0]? == some 0 &&
    (List.range (curve.size - 1)).all fun i => curve[i]! ≤ curve[i + 1]!

private def scheduleString (schedule : Mollu.TraceSchedule.Schedule) : String :=
  String.ofList (List.ofFn fun step : Fin 7 => if schedule step then '1' else '0')

private def replay (input : ReplayInput) : Except String Json := do
  let familyCount := input.family_ids.size
  unless familyCount > 0 && decide input.family_ids.toList.Nodup &&
      input.family_ids.all (· != "") && input.storage_bytes_by_count.size == familyCount &&
      input.storage_bytes_by_count.all validCurve do
    throw "expected unique compatible material IDs and monotone price curves starting at zero"
  unless input.trace_choices.size == 7 && input.trace_choices.all (fun choices => choices.size == 2) do
    throw "expected native and grouped choices for each of seven steps"

  let validUse (use : Nat × Nat) : Bool :=
    use.1 < familyCount && use.2 > 0 && use.2 ≤ input.limit use.1
  unless input.fixed_uses.all validUse && input.trace_choices.all (fun choices => choices.all validUse) do
    throw "consumer demand refers to absent material or exceeds the supported prefix"

  let inventory := Finset.range familyCount
  let fixed := input.fixed_uses.toFinset
  let trace (step : Fin 7) (grouped : Bool) :=
    input.trace_choices[step.val]![if grouped then 1 else 0]!
  let entry (schedule : Mollu.TraceSchedule.Schedule) := Json.mkObj
    [("schedule", toJson (scheduleString schedule)),
     ("coefficient_bytes", toJson (scheduleCost inventory fixed trace input.price schedule)),
     ("maximum_counts", toJson ((List.range familyCount).map
        (required (scheduleUses fixed trace schedule))))]
  let schedules := (Mollu.TraceSchedule.scheduleList 7).mergeSort
    (fun a b => scheduleString a ≤ scheduleString b)
  let selected := select inventory input.limit fixed trace input.price
  return Json.mkObj [("schedules", toJson (schedules.map entry)), ("minimum", toJson (selected.map entry))]

def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "expected a normalized consumer-inventory path")
  let contents ← IO.FS.readFile path
  let input : ReplayInput ← IO.ofExcept (Json.parse contents >>= fromJson?)
  let report ← IO.ofExcept (replay input)
  IO.println report.compress
