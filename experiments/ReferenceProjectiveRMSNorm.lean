import Mollu.ProjectiveRMSNorm
import Mathlib.Data.Fin.VecNotation

namespace Experiments.ReferenceProjectiveRMSNorm

open Mollu.ProjectiveRMSNorm

def sampleN : Fin 2 → ℝ := ![3, 4]

theorem positive_cancel_witness :
    rmsNorm (fun i => sampleN i / 2) 1 = projRmsNorm sampleN 2 1 :=
  rmsNorm_projective_cancel sampleN 2 1 (by norm_num) (by norm_num)

theorem negative_sign_witness :
    rmsNorm (fun i => sampleN i / (-2)) 1 0 = -projRmsNorm sampleN (-2) 1 0 :=
  rmsNorm_negative_sign_obstruction sampleN (-2) 1 (by norm_num) (by norm_num) 0

theorem residual_tree_depth3 :
    denomDegree (balancedCross 3) = 8 ∧ denomDepth (balancedCross 3) = 3 :=
  balancedCross_degree_and_depth 3

theorem residual_chain_depth3 :
    denomDegree (linearCross 3) = 4 ∧ denomDepth (linearCross 3) = 3 :=
  linearCross_degree_and_depth 3

theorem perturbation_witness :
    let δn : Fin 2 → ℝ := ![1 / 100, -1 / 100]
    let sMin : ℝ := (1 : ℝ) * (1 - 1 / 10) ^ 2
    let ΔS : ℝ := (2 * 4 * (1 / 100) + (1 / 100) ^ 2) + 1 * (2 * 3 * (1 / 10) + (1 / 10) ^ 2)
    |projRmsNorm (sampleN + δn) (2 + 1 / 10) 1 0 - projRmsNorm sampleN 2 1 0| ≤
      (1 / 100) / Real.sqrt sMin + 4 * ΔS / (2 * sMin * Real.sqrt sMin) := by
  refine projRmsNorm_perturbation_le (by decide) sampleN ![1 / 100, -1 / 100]
    2 (1 / 10) 1 1 3 4 (1 / 100) (1 / 10)
    (by norm_num) (by norm_num) (by norm_num) (by norm_num) (by norm_num) (by norm_num)
    (fun j => by fin_cases j <;> norm_num [sampleN])
    (fun j => by fin_cases j <;> norm_num)
    (by norm_num) 0

end Experiments.ReferenceProjectiveRMSNorm
