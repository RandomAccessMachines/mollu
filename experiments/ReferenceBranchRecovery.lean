import Mollu.BranchRecovery
import Mollu.NegacyclicLift

open Mollu.BranchProjection
open Mollu.BranchRecovery
open Mollu.NegacyclicLift

-- Y evaluates to ±378 over Z/697; 56−56Y evaluates to (495,314).
private abbrev S := ZMod 697 × ZMod 697
private def root : S := (495, 314)

example : root ^ 2 = (378, 319) := by decide

private theorem twice_root_unit : IsUnit (2 * root) :=
  ⟨⟨(293, 628), (540, 101), by decide, by decide⟩, by decide⟩

example (k : ℕ) (label : S × S → Fin k → ZMod 697) (restore : S → (Fin k → ZMod 697) → S)
    (correct : ∀ p, restore (project root p) (label p) = project root (flip p)) : 2 ≤ k :=
  coordinate_count_le root twice_root_unit 697 2 k (by decide)
    (by simp [S, pow_two]) label restore correct

example : foldedSquareOne (![56] : Fin 1 → ℤ) ![-56] = -6272 := by decide
example : foldedSquareOne (![1, 2] : Fin 2 → ℤ) ![3, 4] = -10 := by decide

example : (697 : ℤ) - 1 ≤ ∑ i : Fin 1, ((![56] i : ℤ) ^ 2 + (![-56] i : ℤ) ^ 2) :=
  energy_of_modular_square_coeff_one 697 (by decide) ![56] ![-56] (by decide)

example : project root (-root, 1) = project root (0, 0) := by decide
example : project root (flip (-root, 1)) ≠ project root (flip (0, 0)) := by decide
