import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Data.Fintype.BigOperators

namespace Mollu.NativeKeyPrefix

open scoped BigOperators

/-- The P residue has a separate type and is retained at every Q prefix. -/
abbrev Limbs {n : ℕ} (P : Type*) (Q : Fin n → Type*) :=
  P × ((q : Fin n) → Q q)

/-- Native one-P keys have one row per Q index and two RLWE components. -/
abbrev Bank {n : ℕ} (P : Type*) (Q : Fin n → Type*) :=
  Fin n → Fin 2 → Limbs P Q

abbrev Digits {n : ℕ} (P : Type*) (Q : Fin n → Type*) :=
  Fin n → Limbs P Q

/-- Restrict rows and Q limbs without changing the active auxiliary basis. -/
def restrict {used full : ℕ} {P : Type*} {Q : Fin full → Type*}
    (fits : used ≤ full) (key : Bank P Q) :
    Bank P (fun q => Q (q.castLE fits)) :=
  fun i c => ((key (i.castLE fits) c).1, fun q => (key (i.castLE fits) c).2 (q.castLE fits))

/-- The active dot product operates independently in each residue ring. -/
def accumulate {used : ℕ} {P : Type*} {Q : Fin used → Type*}
    [Semiring P] [∀ q, Semiring (Q q)]
    (key : Bank P Q) (digits : Digits P Q) (c : Fin 2) : Limbs P Q :=
  (∑ i, (digits i).1 * (key i c).1,
    fun q => ∑ i, (digits i).2 q * (key i c).2 q)

/-- The one-P lowering consumes the same P representative lift on both paths. -/
def switchAt {used : ℕ} {P : Type*} {Q : Fin used → Type*}
    [Semiring P] [∀ q, Ring (Q q)]
    (key : Bank P Q) (digits : Digits P Q)
    (liftP : (q : Fin used) → P → Q q) (inverseP : (q : Fin used) → Q q)
    (c : Fin 2) (q : Fin used) : Q q :=
  let u := accumulate key digits c
  (u.2 q - liftP q u.1) * inverseP q

theorem prefix_accumulator_and_switch {used cap full : ℕ}
    (useFits : used ≤ cap) (capFits : cap ≤ full)
    {P : Type*} {Q : Fin full → Type*} [Semiring P] [∀ q, Ring (Q q)]
    (key : Bank P Q)
    (digits : Digits P (fun q => Q (q.castLE (useFits.trans capFits))))
    (liftP : (q : Fin used) → P → Q (q.castLE (useFits.trans capFits)))
    (inverseP : (q : Fin used) → Q (q.castLE (useFits.trans capFits))) :
    accumulate (restrict (useFits.trans capFits) key) digits =
      accumulate (restrict useFits (restrict capFits key)) digits ∧
    switchAt (restrict (useFits.trans capFits) key) digits liftP inverseP =
      switchAt (restrict useFits (restrict capFits key)) digits liftP inverseP :=
  ⟨rfl, rfl⟩

end Mollu.NativeKeyPrefix
