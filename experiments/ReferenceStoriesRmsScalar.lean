import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum

namespace B323Witness

/-- The target enclosures for held query `[309,489]` force incompatible
common gains on features 19 and 53 of the original residual. -/
theorem no_common_gain (g tA tB : ℝ)
    (targetA : 53909956851 / 10^12 ≤ tA ∧ tA ≤ 53909956852 / 10^12)
    (targetB : -24044130442 / 10^12 ≤ tB ∧ tB ≤ -24044130441 / 10^12) :
    ¬ (|(109906441267 / 8796093022208) * g - tA| ≤ 1 / 2000 ∧
       |(-202516489287 / 35184372088832) * g - tB| ≤ 1 / 2000) := by
  rintro ⟨errorA, errorB⟩
  have lower : (427 : ℝ) / 100 < g := by
    linarith only [targetA.1, (abs_le.mp errorA).1]
  have upper : g < (427 : ℝ) / 100 := by
    linarith only [targetB.1, (abs_le.mp errorB).1]
  exact lt_asymm lower upper

example : ∃ tA tB : ℝ,
    (53909956851 / 10^12 ≤ tA ∧ tA ≤ 53909956852 / 10^12) ∧
    (-24044130442 / 10^12 ≤ tB ∧ tB ≤ -24044130441 / 10^12) := by
  refine ⟨53909956851 / 10^12, -24044130442 / 10^12, ?_⟩
  norm_num

end B323Witness

#print axioms B323Witness.no_common_gain
