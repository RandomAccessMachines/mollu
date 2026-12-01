import Mathlib.Data.List.Forall2
import Mathlib.Data.Rat.Defs
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.TracePlanningBound

/-- Conservative one-step coefficient envelope for a signed permutation and sum. -/
def step (a e : ℚ) : ℚ := 2 * a + e

def envelope (es : List ℚ) : ℚ := es.foldl step 0

private theorem foldFrom_eq (es : List ℚ) (a : ℚ) :
    es.foldl step a = (2 : ℚ)^es.length * a + envelope es := by
  induction es generalizing a with
  | nil => simp [envelope]
  | cons e es inductionHypothesis =>
    change es.foldl step (step a e) = (2 : ℚ)^(es.length + 1) * a + es.foldl step (step 0 e)
    rw [inductionHypothesis (step a e), inductionHypothesis (step 0 e)]
    simp only [step, pow_succ]
    ring

/-- A tail amplifies the earlier coefficient envelope once per remaining step. -/
theorem envelope_append (xs ys : List ℚ) :
    envelope (xs ++ ys) = (2 : ℚ)^ys.length * envelope xs + envelope ys := by
  rw [show envelope (xs ++ ys) = ys.foldl step (envelope xs) by simp [envelope, List.foldl_append]]
  exact foldFrom_eq _ _

private theorem fold_mono {xs ys : List ℚ} (h : List.Forall₂ (· ≤ ·) xs ys)
    (a b : ℚ) (hab : a ≤ b) : xs.foldl step a ≤ ys.foldl step b := by
  induction h generalizing a b with
  | nil => exact hab
  | cons hxy _ ih =>
    apply ih
    unfold step
    linarith

/-- A same-cost replacement that lowers any local radii cannot increase the model envelope. -/
theorem envelope_mono {xs ys : List ℚ} (h : List.Forall₂ (· ≤ ·) xs ys) :
    envelope xs ≤ envelope ys :=
  fold_mono h 0 0 le_rfl

end Mollu.TracePlanningBound
