import Mollu.ConjugateInvariant
import Mathlib.Data.ZMod.Basic
import Mathlib.Data.Fin.VecNotation

namespace Experiments.ReferenceConjugateInvariant

open Mollu.ConjugateInvariant

abbrev Q := ZMod 97

def fVec : Fin (2 * 4) → Q :=
  ![5, 3, 7, 11, 0, -11, -7, -3]

def gVec : Fin (2 * 4) → Q :=
  ![2, 13, 19, 23, 0, -23, -19, -13]

def imagVec : Fin (2 * 4) → Q :=
  ![0, 4, 9, 1, 6, 1, 9, 4]

theorem f_isCI : IsCI fVec := by
  funext i
  fin_cases i <;> decide

theorem g_isCI : IsCI gVec := by
  funext i
  fin_cases i <;> decide

theorem fg_isCI : IsCI (negMul fVec gVec) := isCI_mul f_isCI g_isCI

theorem galois5_f_isCI : IsCI (galois (2 * 4) 5 fVec) := isCI_galois (2 * 4) 5 (by decide) f_isCI

theorem imag_anti : tau imagVec = -imagVec := by
  funext i
  fin_cases i <;> decide

theorem imag_ne_zero : imagVec ≠ 0 := by
  intro h
  have h1 : imagVec 1 = 0 := congrFun h 1
  revert h1
  decide

theorem imag_obstructed : ¬ IsCI imagVec ∧ imagVec + tau imagVec = 0 :=
  imaginary_obstruction (by decide) imagVec imag_anti imag_ne_zero

theorem pack_recover_witness :
    let p := fVec + mulXh gVec
    p + tau p = fVec + fVec ∧ -mulXh (p - tau p) = gVec + gVec :=
  packTwo_recover fVec gVec f_isCI g_isCI

end Experiments.ReferenceConjugateInvariant
