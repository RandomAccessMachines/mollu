import Mollu.ScaleCapacity
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum

open scoped BigOperators

namespace B311Witness

private def q : ℝ := (288230376150876161 : ℝ) * 2251799813554177

private noncomputable def scale : ℝ :=
  170141195820005206756547533889279705815 / 549755813888

/-- The ideal mean law and the mixed packet's centered target mean force
at least one real slot to miss the strict half-unit gate. -/
example (slot target : Fin 4096 → ℝ) (c : ℝ)
    (centered : |c| ≤ q / 2)
    (slotMean : (∑ i, slot i) / 4096 = c / scale)
    (targetMean : (∑ i, target i) / 4096 = -4753390049 / 4096) :
    ∃ i, 1 / 2 ≤ |slot i - target i| := by
  have positive : 0 < scale := by norm_num [scale]
  have capacity : -q / 2 / scale ≤ c / scale := by
    apply (div_le_div_iff_of_pos_right positive).2
    linarith [(abs_le.mp centered).1]
  have gap : (-4753390049 : ℝ) / 4096 + 1 / 2 < -q / 2 / scale := by
    norm_num [q, scale]
  by_contra! every
  have each (i : Fin 4096) : slot i ≤ target i + 1 / 2 := by
    linarith [(abs_lt.mp (every i)).2]
  have sums := Finset.sum_le_sum (s := Finset.univ) (fun i _ => each i)
  rw [Finset.sum_add_distrib, Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul] at sums
  have means : (∑ i, slot i) / 4096 ≤ (∑ i, target i) / 4096 + 1 / 2 := by
    linarith only [sums]
  rw [slotMean, targetMean] at means
  linarith

end B311Witness
