import Mollu.SparseReturnLowering
import Mollu.TraceSchedule

open Mollu.SparseReturnLowering Mollu.TraceSchedule

example : List.ofFn traceGalois = [15873, 31745, 63489, 61441, 57345, 49153, 32769] := by decide

private def monomial (i : Fin 4) : ℤ := if i.val = 2 then 3 else 0

example : coefficientRotation 4 3 monomial 2 = -3 := by decide

private def signedScalar : ℤ →+ ℤ where
  toFun := Neg.neg
  map_zero' := by decide
  map_add' x y := by omega

private def records : List (PhaseStep ℤ) :=
  [⟨signedScalar, -5, 2⟩, ⟨AddMonoidHom.id ℤ, 5, 3⟩]

example :
    actualRun records 7 - idealRun records 4 =
      idealRun records (7 - 4) + propagatedLocal records :=
  trace_phase_expansion records 7 4 (by
    change (-5 : ℤ) = -7 + 2 ∧ 5 = (7 + -5) + 3 ∧ True
    decide)

example :
    actualRun records 7 = 7 ∧ idealRun records (7 - 4) = 0 ∧ propagatedLocal records = 7 := by
  decide

-- Collapse the invariant, non-Trace keys into tag 14 for this byte-cost witness.
-- Tag 0 is the one native key already present in the suffix.
private def keys (j : Fin 7) (grouped : Bool) : ℕ :=
  if grouped then 7 + j.val else j.val

private def resident : Finset ℕ := {0, 14}

private def mib (i : ℕ) : ℕ := if i = 14 then 2917 else if i < 7 then 153 else 133

private def checkUnionFixture : IO Unit := do
  let some chosen := select resident (Finset.range 15) keys mib
    | throw (IO.userError "expected an eligible Trace schedule")
  unless List.ofFn chosen == [false, true, true, true, true, true, true] &&
      unionCost mib resident keys chosen == 3868 &&
      unionCost mib resident keys (fun _ => false) == 3988 &&
      unionCost mib resident keys (fun _ => true) == 4001 do
    throw (IO.userError "unexpected Trace schedule or union cost")

#eval checkUnionFixture

private def p₀ : ℤ := 72057594038321153
private def p₁ : ℤ := 786433
private def product : ℤ := p₀ * p₁

-- Pinned p₀p₁ witness with independent anchors at the odd midpoint and 2^64.
private def pinnedProbes : List (ℤ × ℤ) :=
  [(0, 0), (28334234926169509658624, 28334234926169509658624),
   (28334234926169509658625, -28334234926169509658624),
   (18446744073709551616, 18446744073709551616),
   (56650023108265309765633, -18446744073709551616),
   (56668469852339019317248, -1)]

private def pairRepresentative (u : ℤ) : ℤ :=
  centerCanonical product (canonicalCRT p₀ p₁ (u % p₀) (u % p₁) 620871)

example : ∀ u : ℤ, pairRepresentative u = centeredRemainder product u := fun u =>
  centered_crt_handoff p₀ p₁ u 620871 (by decide) (by decide) (by decide) (by decide)

example : pinnedProbes.all (fun (u, expected) => pairRepresentative u == expected) = true := by decide

private def pair (a b : ℤ) (i : Fin 2) : ℤ := if i.val = 0 then a else b

private def u₀ := pair 240 (-37)
private def u₁ := pair 62 (-56)
private def secret := pair 2 3
private def ideal := pair (-2) 1
private def residual := pair 52 22

private def fromCRT (u : ℤ) : ℤ :=
  centerCanonical 15 (canonicalCRT 3 5 (u % 3) (u % 5) 2)

private theorem divides_centered (u : ℤ) : 15 ∣ u - fromCRT u := by
  have centering := centered_remainder_correct 15 u (by decide) (by decide)
  have handoff := centered_crt_handoff 3 5 u 2 (by decide) (by decide) (by decide) (by decide)
  change fromCRT u = centeredRemainder 15 u at handoff
  rw [handoff]
  exact centering.2.2.1

private def numerator (i : Fin 2) :=
  residual i - fromCRT (u₀ i) - productCoeff (fun j => fromCRT (u₁ j)) secret i

private def loweredPhase (i : Fin 2) :=
  (u₀ i - fromCRT (u₀ i)) / 15 +
    productCoeff (fun j => (u₁ j - fromCRT (u₁ j)) / 15) secret i

example (i : Fin 2) :
    (15 ∣ numerator i) ∧ (17 ∣ loweredPhase i - (ideal i + numerator i / 15)) :=
  lower_integer_phase 15 17 u₀ u₁ (fromCRT ∘ u₀) (fromCRT ∘ u₁) secret ideal residual
    (by decide) (by decide) (fun j => divides_centered (u₀ j)) (fun j => divides_centered (u₁ j)) i

example :
    ∀ i : Fin 2,
      u₀ i + productCoeff u₁ secret i - (15 * ideal i + residual i) = pair 510 0 i ∧
      numerator i = pair 60 15 i ∧
      loweredPhase i = pair 36 2 i ∧
      ideal i + numerator i / 15 = pair 2 2 i := by
  decide
