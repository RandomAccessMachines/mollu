import Mathlib.Analysis.Complex.Basic
import Mathlib.Tactic.Ring

namespace Mollu.CommutedRMS

variable {I K : Type*} [Fintype I] [NormedField K]

/-- The exact difference between normalizing after and before a single affine row's linear part. -/
def rowDifference (a x rIn : I → K) (rOut : K) : K :=
  rOut * (∑ j, a j * x j) - ∑ j, a j * (rIn j * x j)

theorem rowDifference_eq_sum (a x rIn : I → K) (rOut : K) :
    rowDifference a x rIn rOut = ∑ j, (a j * x j) * (rOut - rIn j) := by
  classical
  rw [rowDifference, Finset.mul_sum, ← Finset.sum_sub_distrib]
  apply Finset.sum_congr rfl
  intro j _
  ring

theorem norm_rowDifference_le (a x rIn : I → K) (rOut : K) :
    ‖rowDifference a x rIn rOut‖ ≤ ∑ j, ‖a j‖ * ‖x j‖ * ‖rOut - rIn j‖ := by
  rw [rowDifference_eq_sum]
  calc
    ‖∑ j, (a j * x j) * (rOut - rIn j)‖ ≤ ∑ j, ‖(a j * x j) * (rOut - rIn j)‖ :=
      norm_sum_le _ _
    _ = ∑ j, ‖a j‖ * ‖x j‖ * ‖rOut - rIn j‖ := by simp only [norm_mul]

theorem rowDifference_add_common (a x rIn : I → K) (rOut c : K) :
    rowDifference a x (fun j => rIn j + c) (rOut + c) = rowDifference a x rIn rOut := by
  simp only [rowDifference_eq_sum, add_sub_add_right_eq_sub]

example (a x : I → K) (c : K) : rowDifference a x (fun _ => c) c = 0 := by
  simp [rowDifference_eq_sum]

example : rowDifference (I := Unit) (K := ℂ) (fun _ => 2) (fun _ => 3) (fun _ => 4) 5 = 6 := by
  norm_num [rowDifference_eq_sum]

end Mollu.CommutedRMS
