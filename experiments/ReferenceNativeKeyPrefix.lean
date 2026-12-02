import Mollu.NativeKeyPrefix
import Mathlib.Data.ZMod.Basic

open Mollu.NativeKeyPrefix

private def prime (q : Fin 3) : ℕ := if q = 0 then 17 else if q = 1 then 41 else 73
private abbrev Q (q : Fin 3) := ZMod (prime q)
private abbrev ActiveQ (q : Fin 2) := Q (q.castLE (by decide))

private def key : Bank (ZMod 13) Q :=
  fun i c => (↑(5 * i.val + 10 * c.val + 2),
    fun q => ↑(7 * i.val + 4 * c.val + 3 * q.val + 6))

private def activeFits : 2 ≤ 2 := by decide
private def capFits : 2 ≤ 3 := by decide
private def capped : Bank (ZMod 13) ActiveQ := restrict capFits key

private def witnessDigit (i : Fin 2) : ℤ := if i = 0 then 3 else -4

private def digits : Digits (ZMod 13) ActiveQ :=
  fun i => (↑(witnessDigit i), fun _ => ↑(witnessDigit i))

private def liftP (q : Fin 2) (x : ZMod 13) : ActiveQ q :=
  let r : ℤ := x.val
  ↑(if 6 < r then r - 13 else r : ℤ)

private def inverseP (q : Fin 2) : ActiveQ q := (13 : ActiveQ q)⁻¹

example :
    accumulate (restrict (activeFits.trans capFits) key) digits =
      accumulate (restrict activeFits capped) digits ∧
    switchAt (restrict (activeFits.trans capFits) key) digits liftP inverseP =
      switchAt (restrict activeFits capped) digits liftP inverseP :=
  prefix_accumulator_and_switch activeFits capFits key digits liftP inverseP

example :
    (accumulate capped digits 0).1 = 4 ∧
    (accumulate capped digits 1).1 = 7 ∧
    switchAt capped digits liftP inverseP 0 0 = 1 ∧
    switchAt capped digits liftP inverseP 0 1 = 0 ∧
    switchAt capped digits liftP inverseP 1 0 = 8 ∧
    switchAt capped digits liftP inverseP 1 1 = 32 := by
  decide

private def changedP : Bank (ZMod 13) ActiveQ :=
  fun i c => ((capped i c).1 + (if i = 1 ∧ c = 1 then 1 else 0), (capped i c).2)

example : switchAt changedP digits liftP inverseP 1 0 = 6 := by decide

example : switchAt changedP digits liftP inverseP 1 0 ≠
    switchAt capped digits liftP inverseP 1 0 := by
  decide
