import Mathlib.Data.Nat.Basic
import Mathlib.Tactic.Ring

namespace Mollu.Precision

/-- Nonnegative bounds in a single public fixed error unit. -/
structure Step where
  gain : ℕ
  localError : ℕ
  deriving DecidableEq, Repr

def Step.apply (step : Step) (error : ℕ) : ℕ :=
  step.gain * error + step.localError

def Step.then (first next : Step) : Step :=
  ⟨next.gain * first.gain, next.gain * first.localError + next.localError⟩

theorem Step.monotone (step : Step) {a b : ℕ} (h : a ≤ b) :
    step.apply a ≤ step.apply b :=
  Nat.add_le_add_right (Nat.mul_le_mul_left step.gain h) step.localError

theorem Step.then_apply (first next : Step) (incoming : ℕ) :
    (first.then next).apply incoming = next.apply (first.apply incoming) := by
  simp only [Step.then, Step.apply]
  ring

def envelope : List Step → Step
  | [] => ⟨1, 0⟩
  | first :: rest => first.then (envelope rest)

theorem envelope_correct (steps : List Step) (incoming : ℕ) :
    (envelope steps).apply incoming = steps.foldl (fun e stage => stage.apply e) incoming := by
  induction steps generalizing incoming with
  | nil => simp [envelope, Step.apply]
  | cons stage rest ih => simp [envelope, Step.then_apply, List.foldl_cons, ih]

/-- Each local bound may be conservative. The initial and final errors use the same units. -/
inductive Trace : List Step → ℕ → ℕ → Prop
  | done (error : ℕ) : Trace [] error error
  | step {stage rest current next final} :
      next ≤ stage.apply current → Trace rest next final → Trace (stage :: rest) current final

theorem trace_bounded {steps : List Step} {current final incoming : ℕ}
    (trace : Trace steps current final) (bound : current ≤ incoming) :
    final ≤ (envelope steps).apply incoming := by
  induction trace generalizing incoming with
  | done => simpa [envelope, Step.apply] using bound
  | @step stage rest current next final hstep _ ih =>
    simpa [envelope, Step.then_apply] using ih (hstep.trans (stage.monotone bound))

structure Mode where
  localError : ℕ
  restoredDepth : ℕ
  cost : ℕ
  deriving DecidableEq, Repr

structure Request where
  suffix : Step
  incoming : ℕ
  budget : ℕ
  depth : ℕ

def Fits (request : Request) (mode : Mode) : Prop :=
  request.depth ≤ mode.restoredDepth ∧
    request.suffix.apply (request.incoming + mode.localError) ≤ request.budget

instance (request : Request) (mode : Mode) : Decidable (Fits request mode) := by
  unfold Fits
  infer_instance

/-- Guard subtraction so a zero allowance cannot make already-spent precision feasible. -/
def AllowanceFits (request : Request) (mode : Mode) : Prop :=
  let spent := request.suffix.apply request.incoming
  request.depth ≤ mode.restoredDepth ∧ spent ≤ request.budget ∧
    (request.suffix.gain = 0 ∨ mode.localError ≤ (request.budget - spent) / request.suffix.gain)

theorem fits_iff_allowance (request : Request) (mode : Mode) :
    Fits request mode ↔ AllowanceFits request mode := by
  let spent := request.suffix.apply request.incoming
  let gain := request.suffix.gain
  have hsum : request.suffix.apply (request.incoming + mode.localError) =
      spent + mode.localError * gain := by
    dsimp [Step.apply, spent, gain]
    ring
  change (_ ∧ _) ↔ (_ ∧ spent ≤ _ ∧ (gain = 0 ∨ _ ≤ _ / gain))
  rw [hsum]
  by_cases hz : gain = 0
  · simp [hz]
  · have hp : 0 < gain := Nat.pos_of_ne_zero hz
    simp only [hz, false_or, Nat.le_div_iff_mul_le hp]
    constructor
    · intro ⟨depth, budget⟩
      exact ⟨depth, by omega, by omega⟩
    · intro ⟨depth, spentH, localH⟩
      exact ⟨depth, by omega⟩

/-- Scan a public catalog, retaining its earliest minimum-cost feasible mode. -/
def select (request : Request) : List Mode → Option Mode
  | [] => none
  | mode :: rest =>
    if Fits request mode then
      match select request rest with
      | none => some mode
      | some other => if mode.cost ≤ other.cost then some mode else some other
    else select request rest

theorem select_correct (request : Request) (catalog : List Mode) :
    match select request catalog with
    | none => ∀ mode ∈ catalog, ¬ Fits request mode
    | some mode =>
      mode ∈ catalog ∧ Fits request mode ∧
        ∀ other ∈ catalog, Fits request other → mode.cost ≤ other.cost := by
  induction catalog with
  | nil => simp [select]
  | cons head rest ih =>
    unfold select
    by_cases hfit : Fits request head
    · rw [if_pos hfit]
      cases hother : select request rest with
      | none =>
        rw [hother] at ih
        refine ⟨List.mem_cons_self, hfit, ?_⟩
        intro other hmem hvalid
        rcases List.mem_cons.mp hmem with rfl | hmem
        · exact Nat.le_refl _
        · exact (ih other hmem hvalid).elim
      | some tail =>
        rw [hother] at ih
        obtain ⟨hmemTail, hfitTail, hoptimal⟩ := ih
        by_cases hcost : head.cost ≤ tail.cost
        · simp only [hcost, if_true]
          refine ⟨List.mem_cons_self, hfit, ?_⟩
          intro other hmem hvalid
          rcases List.mem_cons.mp hmem with rfl | hmem
          · exact Nat.le_refl _
          · exact hcost.trans (hoptimal other hmem hvalid)
        · simp only [hcost, if_false]
          refine ⟨List.mem_cons_of_mem _ hmemTail, hfitTail, ?_⟩
          intro other hmem hvalid
          rcases List.mem_cons.mp hmem with rfl | hmem
          · exact Nat.le_of_lt (Nat.lt_of_not_ge hcost)
          · exact hoptimal other hmem hvalid
    · rw [if_neg hfit]
      cases hother : select request rest with
      | none =>
        rw [hother] at ih
        intro other hmem
        rcases List.mem_cons.mp hmem with rfl | hmem
        · exact hfit
        · exact ih other hmem
      | some tail =>
        rw [hother] at ih
        obtain ⟨hmemTail, hfitTail, hoptimal⟩ := ih
        refine ⟨List.mem_cons_of_mem _ hmemTail, hfitTail, ?_⟩
        intro other hmem hvalid
        rcases List.mem_cons.mp hmem with rfl | hmem
        · exact (hfit hvalid).elim
        · exact hoptimal other hmem hvalid

end Mollu.Precision
