import Mollu.TraceSchedule
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Finset.Lattice.Fold

namespace Mollu.ConsumerDemand

open scoped BigOperators

/-- Prefix counts encode unused as zero and Q level L as L + 1. -/
def required {Key : Type*} [DecidableEq Key]
    (uses : Finset (Key × ℕ)) (key : Key) : ℕ :=
  (uses.filter fun use => use.1 = key).sup Prod.snd

def Satisfies {Key : Type*} (uses : Finset (Key × ℕ)) (cap : Key → ℕ) : Prop :=
  ∀ use ∈ uses, use.2 ≤ cap use.1

instance {Key : Type*} [DecidableEq Key]
    (uses : Finset (Key × ℕ)) (cap : Key → ℕ) : Decidable (Satisfies uses cap) :=
  inferInstanceAs (Decidable (∀ use ∈ uses, use.2 ≤ cap use.1))

def storage {Key : Type*} (inventory : Finset Key) (bytes : Key → ℕ → ℕ)
    (cap : Key → ℕ) : ℕ :=
  ∑ key ∈ inventory, bytes key (cap key)

theorem required_le_iff {Key : Type*} [DecidableEq Key]
    (uses : Finset (Key × ℕ)) (cap : Key → ℕ) :
    (∀ key, required uses key ≤ cap key) ↔ Satisfies uses cap := by
  constructor
  · intro bound use mem
    have used : use ∈ uses.filter (fun u => u.1 = use.1) :=
      Finset.mem_filter.mpr ⟨mem, rfl⟩
    exact (Finset.le_sup (f := Prod.snd) used).trans (bound use.1)
  · intro satisfies key
    apply Finset.sup_le
    intro use mem
    obtain ⟨hmem, same⟩ := Finset.mem_filter.mp mem
    exact same ▸ satisfies use hmem

theorem required_min_storage {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (uses : Finset (Key × ℕ))
    (available cap : Key → ℕ) (bytes : Key → ℕ → ℕ)
    (fits : Satisfies uses available) (covers : Satisfies uses cap)
    (monotone : ∀ key ∈ inventory, Monotone (bytes key)) :
    Satisfies uses (required uses) ∧
      (∀ key, required uses key ≤ cap key ∧ required uses key ≤ available key) ∧
      storage inventory bytes (required uses) ≤ storage inventory bytes cap := by
  have minCap := (required_le_iff uses cap).mpr covers
  have fitsStock := (required_le_iff uses available).mpr fits
  refine ⟨(required_le_iff uses (required uses)).mp (fun _ => le_rfl), ?_, ?_⟩
  · exact fun key => ⟨minCap key, fitsStock key⟩
  · exact Finset.sum_le_sum (fun key mem => monotone key mem (minCap key))

def scheduleUses {Key : Type*} [DecidableEq Key]
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (schedule : TraceSchedule.Schedule) : Finset (Key × ℕ) :=
  fixed ∪ Finset.univ.image (fun step => trace step (schedule step))

def Eligible {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (available : Key → ℕ)
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (schedule : TraceSchedule.Schedule) : Prop :=
  Satisfies (scheduleUses fixed trace schedule)
    (fun key => if key ∈ inventory then available key else 0)

instance {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (available : Key → ℕ)
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (schedule : TraceSchedule.Schedule) :
    Decidable (Eligible inventory available fixed trace schedule) :=
  inferInstanceAs (Decidable (Satisfies _ _))

def scheduleCost {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key)
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (bytes : Key → ℕ → ℕ) (schedule : TraceSchedule.Schedule) : ℕ :=
  storage inventory bytes (required (scheduleUses fixed trace schedule))

def select {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (available : Key → ℕ)
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (bytes : Key → ℕ → ℕ) : Option TraceSchedule.Schedule :=
  ((TraceSchedule.scheduleList 7).filter
    (fun s => decide (Eligible inventory available fixed trace s))).argmin
      (scheduleCost inventory fixed trace bytes)

theorem select_min_demand {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (available : Key → ℕ)
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (bytes : Key → ℕ → ℕ) :
    match select inventory available fixed trace bytes with
    | none => ∀ schedule, ¬ Eligible inventory available fixed trace schedule
    | some schedule =>
        schedule ∈ TraceSchedule.catalog ∧ Eligible inventory available fixed trace schedule ∧
          ∀ other, Eligible inventory available fixed trace other →
            scheduleCost inventory fixed trace bytes schedule ≤
              scheduleCost inventory fixed trace bytes other := by
  let candidates := (TraceSchedule.scheduleList 7).filter
    (fun s => decide (Eligible inventory available fixed trace s))
  have membership (s : TraceSchedule.Schedule) :
      s ∈ candidates ↔ Eligible inventory available fixed trace s := by
    simp [candidates, TraceSchedule.mem_scheduleList]
  change match candidates.argmin (scheduleCost inventory fixed trace bytes) with
    | none => _
    | some _ => _
  split
  · rename_i empty
    intro s hs
    simpa [List.argmin_eq_none.mp empty] using (membership s).mpr hs
  · rename_i chosen best
    have memArgmin : chosen ∈ candidates.argmin (scheduleCost inventory fixed trace bytes) := by
      rw [best]
      simp
    refine ⟨(TraceSchedule.catalog_complete chosen).1,
      (membership chosen).mp (List.argmin_mem memArgmin), ?_⟩
    intro other hother
    exact List.le_of_mem_argmin ((membership other).mpr hother) memArgmin

end Mollu.ConsumerDemand
