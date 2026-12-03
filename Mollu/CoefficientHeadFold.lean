import Mollu.SparseReturnLowering

namespace Mollu.CoefficientHeadFold

open scoped BigOperators
open SparseReturnLowering (productCoeff)

/-- The gain polynomial stores a dense prefix of head coefficients. -/
def gainPolynomial {heads features : ℕ} (gain : Fin heads → ℤ)
    (i : Fin (heads * features)) : ℤ :=
  if h : i.val < heads then gain ⟨i.val, h⟩ else 0

/-- One selected coefficient after multiplying the gain and value polynomials. -/
def outputIndex {heads features : ℕ} (positive : 0 < heads)
    (f : Fin features) : Fin (heads * features) :=
  ⟨heads * f.val + (heads - 1), by
    have room := Nat.mul_le_mul_left heads (Nat.succ_le_of_lt f.isLt)
    rw [Nat.mul_succ] at room
    omega⟩

/-- Values are put in reverse head order within each feature block. -/
def valueIndex {heads features : ℕ} (positive : 0 < heads)
    (f : Fin features) (h : Fin heads) : Fin (heads * features) :=
  ⟨(outputIndex positive f).val - h.val,
    (Nat.sub_le _ _).trans_lt (outputIndex positive f).isLt⟩

theorem selected_product_coeff {heads features : ℕ} (positive : 0 < heads)
    (f : Fin features) (gain : Fin heads → ℤ) (value : Fin (heads * features) → ℤ) :
    productCoeff (gainPolynomial gain) value (outputIndex positive f) =
      ∑ h : Fin heads, gain h * value (valueIndex positive f h) := by
  let k := outputIndex positive f
  let n := heads * features
  have prefixFits : heads ≤ n := by
    have hf := f.isLt
    have := Nat.mul_le_mul_left heads (show 1 ≤ features by omega)
    simpa [n] using this
  let embed : Fin heads ↪ Fin n := Fin.castLEEmb prefixFits
  have restrict (i : Fin n) (outside : i ∉ Finset.univ.image embed) :
      ¬ i.val < heads := by
    intro hi
    apply outside
    exact Finset.mem_image.mpr ⟨⟨i.val, hi⟩, Finset.mem_univ _, Fin.ext rfl⟩
  let entry (i j : Fin n) : ℤ :=
    (if i.val + j.val = k.val then 1 else if i.val + j.val = n + k.val then -1 else 0) *
      gainPolynomial gain i * value j
  change (∑ i : Fin n, ∑ j : Fin n, entry i j) = _
  calc
    _ = ∑ i ∈ Finset.univ.image embed, ∑ j : Fin n, entry i j := by
      symm
      apply Finset.sum_subset (Finset.subset_univ _)
      intro i _ outside
      simp [entry, gainPolynomial, restrict i outside]
    _ = ∑ h : Fin heads, ∑ j : Fin n, entry (embed h) j :=
      Finset.sum_image embed.injective.injOn
    _ = _ := by
      apply Finset.sum_congr rfl
      intro h _
      have hi : (embed h).val = h.val := rfl
      have before : h.val ≤ k.val := by
        have := h.isLt
        dsimp [k, outputIndex]
        omega
      have valuePos : (valueIndex positive f h).val = k.val - h.val := rfl
      have gainAt : gainPolynomial gain (embed h) = gain h := by
        simp [gainPolynomial, hi, h.isLt]
      rw [Finset.sum_eq_single (valueIndex positive f h)]
      · simp [entry, hi, valuePos, Nat.add_sub_of_le before, gainAt]
      · intro j _ different
        have sumOff : h.val + j.val ≠ k.val := by
          intro atTarget
          apply different
          apply Fin.ext
          rw [valuePos]
          omega
        have noWrap : h.val + j.val ≠ n + k.val := by
          have := j.isLt
          omega
        simp [entry, hi, sumOff, noWrap]
      · simp

end Mollu.CoefficientHeadFold
