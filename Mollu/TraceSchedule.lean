import Mollu.TraceExact
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Data.Fintype.BigOperators
import Mathlib.Data.Int.ModEq
import Mathlib.Data.List.MinMax

namespace Mollu.TraceSchedule

open scoped BigOperators

abbrev Schedule := Fin 7 → Bool

/-- Observed rotation and its local residual for a chosen step on one ciphertext path. -/
structure PhaseStep (R : Type*) [AddCommGroup R] where
  sigma : R →+ R
  rotated : R
  error : R

/-- Each local phase equation refers to the actual entering phase. -/
def LocalPhases {R : Type*} [AddCommGroup R] (v : R) : List (PhaseStep R) → Prop
  | [] => True
  | s :: rest => s.rotated = s.sigma v + s.error ∧ LocalPhases (v + s.rotated) rest

def actualRun {R : Type*} [AddCommGroup R] : List (PhaseStep R) → R → R
  | [], v => v
  | s :: rest, v => actualRun rest (v + s.rotated)

def idealRun {R : Type*} [AddCommGroup R] : List (PhaseStep R) → R → R
  | [], u => u
  | s :: rest, u => idealRun rest (u + s.sigma u)

/-- Each local residual is propagated by exactly the remaining ideal updates. -/
def propagatedLocal {R : Type*} [AddCommGroup R] : List (PhaseStep R) → R
  | [] => 0
  | s :: rest => idealRun rest s.error + propagatedLocal rest

private theorem idealRun_add {R : Type*} [AddCommGroup R]
    (records : List (PhaseStep R)) (a b : R) :
    idealRun records (a + b) = idealRun records a + idealRun records b := by
  induction records generalizing a b with
  | nil => rfl
  | cons s rest ih =>
    simp only [idealRun, map_add]
    rw [show a + b + (s.sigma a + s.sigma b) = (a + s.sigma a) + (b + s.sigma b) by abel]
    exact ih _ _

theorem trace_phase_expansion {R : Type*} [AddCommGroup R]
    (records : List (PhaseStep R)) (v u : R)
    (localPhase : LocalPhases v records) :
    actualRun records v - idealRun records u =
      idealRun records (v - u) + propagatedLocal records := by
  induction records generalizing v u with
  | nil => simp [actualRun, idealRun, propagatedLocal]
  | cons s rest ih =>
    obtain ⟨phase, tailPhase⟩ := localPhase
    simp only [actualRun, idealRun, propagatedLocal]
    rw [ih _ _ tailPhase, Mollu.TraceExact.propagate_step _ _ _ _ _ phase, idealRun_add]
    abel

private def coefficientTerm {A : Type*} [AddCommGroup A] (n g source target : ℕ) (a : A) : A :=
  let k := source * g % (2 * n)
  if k < n then
    if k = target then a else 0
  else if k - n = target then -a else 0

/-- Coefficient action of the forward negacyclic monomial substitution. -/
def coefficientRotation {A : Type*} [AddCommGroup A] (n g : ℕ) :
    (Fin n → A) →+ (Fin n → A) where
  toFun v j := ∑ i : Fin n, coefficientTerm n g i.val j.val (v i)
  map_zero' := by
    funext j
    apply Finset.sum_eq_zero
    intro i _
    simp [coefficientTerm]
  map_add' v u := by
    funext j
    change (∑ i : Fin n, coefficientTerm n g i.val j.val (v i + u i)) =
      (∑ i : Fin n, coefficientTerm n g i.val j.val (v i)) +
        (∑ i : Fin n, coefficientTerm n g i.val j.val (u i))
    rw [← Finset.sum_add_distrib]
    apply Finset.sum_congr rfl
    intro i _
    simp only [coefficientTerm]
    split_ifs <;> simp [add_comm]

/-- The pinned degree-32768 and 128-slot Trace order after modular normalization. -/
def traceGalois (j : Fin 7) : ℕ :=
  #[15873, 31745, 63489, 61441, 57345, 49153, 32769][j.val]'(by exact j.isLt)

def selectedTraceSteps {A : Type*} [AddCommGroup A] (schedule : Schedule)
    (rotated errors : Fin 7 → Bool → Fin 32768 → A) : List (PhaseStep (Fin 32768 → A)) :=
  List.ofFn fun j : Fin 7 =>
    ⟨coefficientRotation 32768 (traceGalois j), rotated j (schedule j), errors j (schedule j)⟩

theorem seven_step_phase {A : Type*} [AddCommGroup A]
    (schedule : Schedule)
    (rotated errors : Fin 7 → Bool → Fin 32768 → A)
    (v u : Fin 32768 → A) :
    let records := selectedTraceSteps schedule rotated errors
    LocalPhases v records →
      actualRun records v - idealRun records u =
        idealRun records (v - u) + propagatedLocal records :=
  trace_phase_expansion _ _ _

def catalog : Finset Schedule := Finset.univ

theorem catalog_complete (schedule : Schedule) :
    schedule ∈ catalog ∧ catalog.card = 128 := by
  simp [catalog, Fintype.card_pi]

def unionKeys {Key : Type*} [DecidableEq Key] (resident : Finset Key)
    (key : Fin 7 → Bool → Key) (schedule : Schedule) : Finset Key :=
  resident ∪ Finset.univ.image (fun j => key j (schedule j))

def Eligible {Key : Type*} [DecidableEq Key] (resident available : Finset Key)
    (key : Fin 7 → Bool → Key) (schedule : Schedule) : Prop :=
  unionKeys resident key schedule ⊆ available

instance {Key : Type*} [DecidableEq Key] (resident available : Finset Key)
    (key : Fin 7 → Bool → Key) (schedule : Schedule) :
    Decidable (Eligible resident available key schedule) :=
  inferInstanceAs (Decidable (_ ⊆ _ : Prop))

def unionCost {Key : Type*} [DecidableEq Key] (bytes : Key → ℕ) (resident : Finset Key)
    (key : Fin 7 → Bool → Key) (schedule : Schedule) : ℕ :=
  ∑ entry ∈ unionKeys resident key schedule, bytes entry

/-- The list representation preserves the choices needed by the executable scan. -/
private def scheduleList : (n : ℕ) → List (Fin n → Bool)
  | 0 => [Fin.elim0]
  | n + 1 => (scheduleList n).flatMap fun tail => [Fin.cases false tail, Fin.cases true tail]

private theorem mem_scheduleList {n : ℕ} (s : Fin n → Bool) : s ∈ scheduleList n := by
  induction n with
  | zero =>
    have eq : s = Fin.elim0 := funext fun i => Fin.elim0 i
    simp [scheduleList, eq]
  | succ n ih =>
    let tail : Fin n → Bool := fun j => s j.succ
    have eq : Fin.cases (s 0) tail = s := by
      funext j
      cases j using Fin.cases with
      | zero => simp
      | succ j => simp [tail]
    unfold scheduleList
    refine List.mem_flatMap.mpr ⟨tail, ih tail, ?_⟩
    cases h : s 0 with
    | false =>
      rw [h] at eq
      exact List.mem_cons.mpr (Or.inl eq.symm)
    | true =>
      rw [h] at eq
      exact List.mem_cons.mpr (Or.inr (List.mem_cons.mpr (Or.inl eq.symm)))

def select {Key : Type*} [DecidableEq Key] (resident available : Finset Key)
    (key : Fin 7 → Bool → Key) (bytes : Key → ℕ) : Option Schedule :=
  ((scheduleList 7).filter (fun s => decide (Eligible resident available key s))).argmin
    (unionCost bytes resident key)

theorem select_min_union {Key : Type*} [DecidableEq Key]
    (resident available : Finset Key) (key : Fin 7 → Bool → Key)
    (bytes : Key → ℕ) :
    match select resident available key bytes with
    | none => ∀ schedule, ¬ Eligible resident available key schedule
    | some schedule =>
        schedule ∈ catalog ∧ Eligible resident available key schedule ∧
          ∀ other, Eligible resident available key other →
            unionCost bytes resident key schedule ≤ unionCost bytes resident key other := by
  let candidates := (scheduleList 7).filter (fun s => decide (Eligible resident available key s))
  have membership (s : Schedule) :
      s ∈ candidates ↔ Eligible resident available key s := by
    simp [candidates, mem_scheduleList]
  unfold select
  change match candidates.argmin (unionCost bytes resident key) with
    | none => _
    | some _ => _
  split
  · rename_i empty
    intro s hs
    simpa [List.argmin_eq_none.mp empty] using (membership s).mpr hs
  · rename_i chosen best
    have memArgmin : chosen ∈ candidates.argmin (unionCost bytes resident key) := by
      rw [best]
      simp
    refine ⟨(catalog_complete chosen).1, (membership chosen).mp (List.argmin_mem memArgmin), ?_⟩
    intro other hother
    exact List.le_of_mem_argmin ((membership other).mpr hother) memArgmin

/-- Two canonical limbs reconstructed with the same modular delta as the exercised Go path. -/
def canonicalCRT (p₀ p₁ a₀ a₁ inv : ℤ) : ℤ :=
  a₀ + p₀ * (((a₁ + p₁ - a₀ % p₁) % p₁ * inv) % p₁)

theorem canonical_crt_correct (p₀ p₁ a₀ a₁ inv : ℤ)
    (hp₀ : 0 < p₀) (hp₁ : 0 < p₁)
    (ha₀ : 0 ≤ a₀ ∧ a₀ < p₀) (ha₁ : 0 ≤ a₁ ∧ a₁ < p₁)
    (hinv : p₀ * inv ≡ 1 [ZMOD p₁]) :
    let r := canonicalCRT p₀ p₁ a₀ a₁ inv
    0 ≤ r ∧ r < p₀ * p₁ ∧ r ≡ a₀ [ZMOD p₀] ∧ r ≡ a₁ [ZMOD p₁] := by
  let delta := (a₁ + p₁ - a₀ % p₁) % p₁
  let digit := (delta * inv) % p₁
  change 0 ≤ a₀ + p₀ * digit ∧ a₀ + p₀ * digit < p₀ * p₁ ∧
    a₀ + p₀ * digit ≡ a₀ [ZMOD p₀] ∧ a₀ + p₀ * digit ≡ a₁ [ZMOD p₁]
  have dnonneg : 0 ≤ digit := Int.emod_nonneg _ (ne_of_gt hp₁)
  have dlt : digit < p₁ := Int.emod_lt_of_pos _ hp₁
  refine ⟨add_nonneg ha₀.1 (mul_nonneg hp₀.le dnonneg), ?_, ?_, ?_⟩
  · have hmul := mul_le_mul_of_nonneg_left (show digit + 1 ≤ p₁ by omega) hp₀.le
    rw [mul_add, mul_one] at hmul
    omega
  · exact Int.add_modulus_mul_modEq_iff.mpr (Int.ModEq.refl _)
  · have shifted : a₁ + p₁ - a₀ % p₁ ≡ a₁ % p₁ - a₀ [ZMOD p₁] := by
      simpa using ((Int.mod_modEq a₁ p₁).symm.add Int.modulus_modEq_zero).sub (Int.mod_modEq a₀ p₁)
    rw [Int.emod_eq_of_lt ha₁.1 ha₁.2] at shifted
    have deltaEq : delta ≡ a₁ - a₀ [ZMOD p₁] := (Int.mod_modEq _ _).trans shifted
    have hdigit : digit ≡ delta * inv [ZMOD p₁] := Int.mod_modEq _ _
    have hprod : p₀ * (delta * inv) ≡ delta [ZMOD p₁] := by
      convert hinv.mul_left delta using 1 <;> ring
    convert ((hdigit.mul_left p₀).trans (hprod.trans deltaEq)).add_left a₀ using 1
    ring

/-- Odd product centering uses a strict comparison with its floor midpoint. -/
def centerCanonical (P r : ℤ) : ℤ := if P / 2 < r then r - P else r

def centeredRemainder (P u : ℤ) : ℤ := centerCanonical P (u % P)

theorem center_canonical_correct (P r : ℤ) (hP : 0 < P)
    (odd : P % 2 = 1) (canonical : 0 ≤ r ∧ r < P) :
    let ρ := centerCanonical P r;
    -P < 2 * ρ ∧ 2 * ρ < P ∧ ρ ≡ r [ZMOD P] := by
  obtain ⟨hr, hrP⟩ := canonical
  unfold centerCanonical
  split
  · refine ⟨by omega, by omega, ?_⟩
    exact Int.sub_modulus_modEq_iff.mpr (Int.ModEq.refl _)
  · exact ⟨by omega, by omega, Int.ModEq.refl _⟩

theorem centered_remainder_correct (P u : ℤ) (hP : 0 < P) (odd : P % 2 = 1) :
    let ρ := centeredRemainder P u;
    -P < 2 * ρ ∧ 2 * ρ < P ∧ (P ∣ u - ρ) ∧ P * ((u - ρ) / P) = u - ρ := by
  obtain ⟨lo, hi, congruent⟩ :=
    center_canonical_correct P (u % P) hP odd
      ⟨Int.emod_nonneg _ (ne_of_gt hP), Int.emod_lt_of_pos _ hP⟩
  have divisible : P ∣ u - centeredRemainder P u :=
    (congruent.trans (Int.mod_modEq _ _)).dvd
  exact ⟨lo, hi, divisible, by rw [mul_comm P, Int.ediv_mul_cancel divisible]⟩

theorem centered_crt_handoff (p₀ p₁ u inv : ℤ)
    (hp₀ : 0 < p₀) (hp₁ : 0 < p₁) (coprime : p₀.natAbs.Coprime p₁.natAbs)
    (hinv : p₀ * inv ≡ 1 [ZMOD p₁]) :
    centerCanonical (p₀ * p₁) (canonicalCRT p₀ p₁ (u % p₀) (u % p₁) inv) =
      centeredRemainder (p₀ * p₁) u := by
  obtain ⟨h0, hlt, eq0, eq1⟩ :=
    canonical_crt_correct p₀ p₁ (u % p₀) (u % p₁) inv hp₀ hp₁
      ⟨Int.emod_nonneg _ (ne_of_gt hp₀), Int.emod_lt_of_pos _ hp₀⟩
      ⟨Int.emod_nonneg _ (ne_of_gt hp₁), Int.emod_lt_of_pos _ hp₁⟩ hinv
  have agree := ((Int.modEq_and_modEq_iff_modEq_mul coprime).mp
    ⟨eq0.trans (Int.mod_modEq _ _), eq1.trans (Int.mod_modEq _ _)⟩).eq
  rw [Int.emod_eq_of_lt h0 hlt] at agree
  rw [agree]
  rfl

end Mollu.TraceSchedule
