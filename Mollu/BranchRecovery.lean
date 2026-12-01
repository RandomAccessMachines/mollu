import Mollu.BranchProjection
import Mathlib.SetTheory.Cardinal.Finite

namespace Mollu.BranchRecovery

open Mollu.BranchProjection

variable {S A I : Type*} [CommRing S]

/-- Fix the retained value and choose the odd coordinate freely. -/
def fiberPoint (u r odd : S) : S × S := (r - u * odd, odd)

private theorem project_fiberPoint (u r odd : S) : project u (fiberPoint u r odd) = r := by
  simp [fiberPoint, project]

private theorem flip_fiberPoint (u r odd : S) :
    project u (flip (fiberPoint u r odd)) = r - (2 * u) * odd := by
  change (r - u * odd) + u * (-odd) = r - (2 * u) * odd
  ring

theorem fiber_injective (u r : S) (unit : IsUnit (2 * u))
    (label : S × S → A) (restore : S → A → S)
    (correct : ∀ p, restore (project u p) (label p) = project u (flip p)) :
    Function.Injective (fun odd => label (fiberPoint u r odd)) := by
  intro x y labels
  have relation :=
    (correct (fiberPoint u r x)).symm.trans
      ((congrArg₂ restore
          ((project_fiberPoint u r x).trans (project_fiberPoint u r y).symm) labels).trans
          (correct (fiberPoint u r y)))
  simp only [flip_fiberPoint] at relation
  have product_eq : (2 * u) * x = (2 * u) * y := by
    simpa only [sub_sub_cancel] using congrArg (fun value => r - value) relation
  obtain ⟨w, hw⟩ := unit
  rw [← hw] at product_eq
  have undo := congrArg (fun value => (↑(w⁻¹) : S) * value) product_eq
  simpa only [← mul_assoc, Units.inv_mul, one_mul] using undo

theorem state_injective (u : S) (unit : IsUnit (2 * u))
    (label : S × S → A) (restore : S → A → S)
    (correct : ∀ p, restore (project u p) (label p) = project u (flip p)) :
    Function.Injective (fun p => (project u p, label p)) := by
  intro x y state_eq
  have project_eq : project u x = project u y := congrArg Prod.fst state_eq
  have labels : label x = label y := congrArg Prod.snd state_eq
  have represent (p : S × S) : fiberPoint u (project u p) p.2 = p := by
    ext <;> simp [fiberPoint, project]
  have odd : x.2 = y.2 := by
    apply fiber_injective u (project u x) unit label restore correct
    change label (fiberPoint u (project u x) x.2) = label (fiberPoint u (project u x) y.2)
    rw [represent x, project_eq, represent y]
    exact labels
  calc
    x = fiberPoint u (project u x) x.2 := (represent x).symm
    _ = fiberPoint u (project u y) y.2 := by rw [project_eq, odd]
    _ = y := represent y

theorem fiber_card_le [Finite A] (u : S) (unit : IsUnit (2 * u))
    (label : S × S → A) (restore : S → A → S)
    (correct : ∀ p, restore (project u p) (label p) = project u (flip p)) :
    Nat.card S ≤ Nat.card A :=
  Nat.card_le_card_of_injective _ (fiber_injective u 0 unit label restore correct)

theorem coordinate_count_le (u : S) (unit : IsUnit (2 * u)) (q m k : ℕ)
    (q_one : 1 < q) (size : Nat.card S = q ^ m)
    (label : S × S → Fin k → ZMod q) (restore : S → (Fin k → ZMod q) → S)
    (correct : ∀ p, restore (project u p) (label p) = project u (flip p)) :
    m ≤ k := by
  letI : NeZero q := ⟨by omega⟩
  have bound := fiber_card_le u unit label restore correct
  rw [size] at bound
  have exponent_bound : q ^ m ≤ q ^ k := by
    simpa [Nat.card_fun] using bound
  exact (Nat.pow_le_pow_iff_right q_one).mp exponent_bound

theorem restricted_restore_iff (u : S) (phase : I → S × S) (label : I → A) :
    (∃ restore : S → A → S, ∀ i,
      restore (project u (phase i)) (label i) = project u (flip (phase i))) ↔
    (∀ i j, project u (phase i) = project u (phase j) → label i = label j →
      project u (flip (phase i)) = project u (flip (phase j))) := by
  constructor
  · rintro ⟨restore, correct⟩ i j project_eq labels
    exact (correct i).symm.trans ((congrArg₂ restore project_eq labels).trans (correct j))
  · intro distinguish
    classical
    let restore (value : S) (tag : A) : S :=
      if available : ∃ i, project u (phase i) = value ∧ label i = tag then
        project u (flip (phase (Classical.choose available)))
      else 0
    refine ⟨restore, fun i => ?_⟩
    have available : ∃ j, project u (phase j) = project u (phase i) ∧ label j = label i :=
      ⟨i, rfl, rfl⟩
    have matched := Classical.choose_spec available
    simpa only [restore, dif_pos available] using
      distinguish (Classical.choose available) i matched.1 matched.2

/-- Flipped values that occur at a fixed retained branch value. -/
def FiberTargets (u : S) (phase : I → S × S) (r : S) :=
  {t : S // ∃ i, project u (phase i) = r ∧ project u (flip (phase i)) = t}

theorem restricted_fiber_card_le [Finite A] (u r : S)
    (phase : I → S × S) (label : I → A) (restore : S → A → S)
    (correct : ∀ i, restore (project u (phase i)) (label i) = project u (flip (phase i))) :
    Nat.card (FiberTargets u phase r) ≤ Nat.card A := by
  classical
  let witness (t : FiberTargets u phase r) : I := Classical.choose t.property
  have recovery (t : FiberTargets u phase r) : restore r (label (witness t)) = t.val := by
    have found := Classical.choose_spec t.property
    calc
      _ = restore (project u (phase (witness t))) (label (witness t)) :=
        congrArg (fun retained => restore retained (label (witness t))) found.1.symm
      _ = t.val := (correct (witness t)).trans found.2
  refine Nat.card_le_card_of_injective (fun t => label (witness t)) ?_
  intro x y labels
  apply Subtype.ext
  exact (recovery x).symm.trans ((congrArg (restore r) labels).trans (recovery y))

end Mollu.BranchRecovery
