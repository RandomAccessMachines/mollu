import Mollu.RawSelectorDepth
import Mathlib.Algebra.Polynomial.Div
import Mathlib.Data.Finset.Card
import Mathlib.Tactic.Ring

namespace Mollu.ProjectionIngress

/-- Signed nearest-even rounding with divisor `2 * half` when `half > 0`. -/
def roundEven (word half : ℤ) : ℤ :=
  let quotient := word / (2 * half)
  let remainder := word % (2 * half)
  quotient + if half < remainder ∨ (remainder = half ∧ quotient % 2 = 1) then 1 else 0

/-- Positive dyadic alignment does not change whether the shorter sticky word vanishes. -/
theorem scaled_remainder_zero_iff (d m z : ℤ) (positive : 0 < d) :
    (d * z) % (d * m) = 0 ↔ z % m = 0 := by
  rw [Int.mul_emod_mul_of_pos _ _ positive]
  simp [mul_eq_zero, ne_of_gt positive]

/-- The narrower signed quotient and remainder give the original nearest-even result. -/
theorem round_even_scale (d h z : ℤ) (positive : 0 < d) :
    roundEven (d * z) (d * h) = roundEven z h := by
  unfold roundEven
  have divisor : 2 * (d * h) = d * (2 * h) := by ring
  simp only [divisor, Int.mul_ediv_mul_of_pos _ _ positive, Int.mul_emod_mul_of_pos _ _ positive]
  simp [Int.mul_lt_mul_left positive, mul_right_inj' (ne_of_gt positive)]

/-- An exact raw-input circuit must have room in its degree bound for each plateau point. -/
theorem depth_from_flat_interval {p : ℕ} [Fact p.Prime]
    (c : RawSelectorDepth.Circuit (ZMod p)) (start count : ℕ) (gain : ZMod p)
    (within_field : start + count ≤ p)
    (flat : ∀ a : ℕ, start ≤ a → a < start + count → c.polynomial.eval (a : ZMod p) = gain)
    (different_at_zero : c.polynomial.eval 0 ≠ gain) : count ≤ 2 ^ c.depth := by
  let interval := Finset.Ico start (start + count)
  let castInput (a : ℕ) : ZMod p := a
  let difference := c.polynomial - Polynomial.C gain
  have castInjective : Set.InjOn castInput ↑interval := by
    intro a ha b hb eq
    have ha' := (Finset.mem_Ico.mp (Finset.mem_coe.mp ha)).2
    have hb' := (Finset.mem_Ico.mp (Finset.mem_coe.mp hb)).2
    have heq := (ZMod.natCast_eq_natCast_iff' a b p).mp eq
    rwa [Nat.mod_eq_of_lt (ha'.trans_le within_field), Nat.mod_eq_of_lt (hb'.trans_le within_field)] at heq
  have different : difference ≠ 0 := by
    intro eq
    apply different_at_zero
    exact sub_eq_zero.mp (by simpa [difference] using congrArg (Polynomial.eval 0) eq)
  have bounded : (interval.image castInput).card ≤ difference.natDegree := by
    apply Polynomial.card_le_degree_of_subset_roots
    intro x hx
    obtain ⟨a, ha, rfl⟩ := Finset.mem_image.mp (Finset.mem_def.mpr hx)
    have h := Finset.mem_Ico.mp ha
    exact (Polynomial.mem_roots different).2 (by simp [difference, castInput, flat a h.1 h.2])
  have degree : difference.natDegree ≤ 2 ^ c.depth := by
    exact (Polynomial.natDegree_sub_le _ _).trans
      (max_le c.natDegree_polynomial_le (by simp))
  simpa [Finset.card_image_iff.mpr castInjective, interval] using bounded.trans degree

/-- Exact difference-dot term discarded by the B156 centered split. -/
theorem split_difference_residual (B qH qL k0H k0L k1H k1L : ℤ) :
    (B * qH + qL) * ((B * k0H + k0L) - (B * k1H + k1L)) -
      B * (qH * ((B * k0H + k0L) - (B * k1H + k1L)) + qL * (k0H - k1H)) =
    qL * (k0L - k1L) := by
  ring

/-- A finite band permits at most one degree-bounded fiber for each possible output. -/
theorem scalar_image_capacity {F : Type*} [Field F] (inputs outputs : Finset F)
    (numerator denominator : Polynomial F)
    (covers : ∀ x ∈ inputs, ∃ y ∈ outputs, numerator.eval x = y * denominator.eval x)
    (nonidentity : ∀ y ∈ outputs, numerator - Polynomial.C y * denominator ≠ 0) :
    inputs.card ≤ outputs.card * max numerator.natDegree denominator.natDegree := by
  classical
  let fiber (y : F) := inputs.filter (fun x => numerator.eval x = y * denominator.eval x)
  have covered : inputs ⊆ outputs.biUnion fiber := by
    intro x hx
    obtain ⟨y, hy, eq⟩ := covers x hx
    exact Finset.mem_biUnion.mpr ⟨y, hy, Finset.mem_filter.mpr ⟨hx, eq⟩⟩
  have bound (y : F) (hy : y ∈ outputs) : (fiber y).card ≤
      max numerator.natDegree denominator.natDegree := by
    let difference := numerator - Polynomial.C y * denominator
    have subset : (fiber y).val ⊆ difference.roots := by
      intro x hx
      have h := (Finset.mem_filter.mp (Finset.mem_def.mpr hx)).2
      exact (Polynomial.mem_roots (nonidentity y hy)).mpr (by simp [h])
    have mulDegree : (Polynomial.C y * denominator).natDegree ≤ denominator.natDegree := by
      have aux : (Polynomial.C y * denominator).natDegree ≤
          (Polynomial.C y).natDegree + denominator.natDegree := Polynomial.natDegree_mul_le
      simpa using aux
    exact (Polynomial.card_le_degree_of_subset_roots subset).trans
      ((Polynomial.natDegree_sub_le _ _).trans
        (max_le (le_max_left _ _) (mulDegree.trans (le_max_right _ _))))
  calc
    inputs.card ≤ (outputs.biUnion fiber).card := Finset.card_le_card covered
    _ ≤ ∑ y ∈ outputs, (fiber y).card := Finset.card_biUnion_le
    _ ≤ ∑ _ ∈ outputs, max numerator.natDegree denominator.natDegree := Finset.sum_le_sum bound
    _ = _ := by simp

/-- A strictly positive difference of no-wrap integer evaluations is at least the input gap. -/
theorem no_wrap_polynomial_gap (p : Polynomial ℤ) (a b : ℤ) (increases : p.eval a < p.eval b) :
    b - a ≤ p.eval b - p.eval a :=
  Int.le_of_dvd (sub_pos.mpr increases) (Polynomial.sub_dvd_eval_sub b a p)

end Mollu.ProjectionIngress
