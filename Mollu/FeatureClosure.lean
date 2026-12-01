import Mathlib.Data.Matrix.Basis
import Mathlib.LinearAlgebra.Dimension.Constructions
import Mathlib.LinearAlgebra.Dimension.StrongRankCondition

namespace Mollu.FeatureClosure

variable {F C K : Type*} [Field F] [AddCommGroup C] [Module F C] [Fintype K]

/-- A separating exact family containing 1 cannot remain a proper multiplicatively closed
    subspace of the functions on a finite key set. -/
theorem eval_surjective (ev : C →ₗ[F] (K → F))
    (one : (1 : K → F) ∈ LinearMap.range ev)
    (closed : ∀ p q, p ∈ LinearMap.range ev → q ∈ LinearMap.range ev →
      p * q ∈ LinearMap.range ev)
    (separates : ∀ x y : K, x ≠ y → ∃ c : C, ev c x ≠ ev c y) :
    Function.Surjective ev := by
  classical
  let image := LinearMap.range ev
  have indicator (x : K) : Pi.single x (1 : F) ∈ image := by
    have existsFactor (y : K) :
        ∃ f : K → F, f ∈ image ∧ f x = 1 ∧ (y ≠ x → f y = 0) := by
      by_cases same : y = x
      · exact ⟨1, one, rfl, fun different => (different same).elim⟩
      · obtain ⟨c, hc⟩ := separates x y fun h => same h.symm
        let factor : K → F := (ev c x - ev c y)⁻¹ • (ev c - ev c y • (1 : K → F))
        refine ⟨factor, image.smul_mem _
          (image.sub_mem ⟨c, rfl⟩ (image.smul_mem _ one)), ?_, ?_⟩
        · change (ev c x - ev c y)⁻¹ * (ev c x - ev c y * 1) = 1
          rw [mul_one, inv_mul_cancel₀ (sub_ne_zero.mpr hc)]
        · intro _
          change (ev c x - ev c y)⁻¹ * (ev c y - ev c y * 1) = 0
          simp
    choose factor hFactor hOne hZero using existsFactor
    have product_mem (s : Finset K) : (∏ y ∈ s, factor y) ∈ image := by
      induction s using Finset.induction_on with
      | empty => simpa using one
      | @insert y s hy ih => simpa only [Finset.prod_insert hy] using closed _ _ (hFactor y) ih
    have product_eq : (∏ y : K, factor y) = Pi.single x (1 : F) := by
      ext z
      rw [Finset.prod_apply]
      by_cases same : z = x
      · subst z
        simp [hOne]
      · rw [Pi.single_eq_of_ne same]
        exact Finset.prod_eq_zero (Finset.mem_univ z) (hZero z same)
    rw [← product_eq]
    exact product_mem Finset.univ
  intro f
  have sum_eq : (∑ x : K, f x • (Pi.single x 1 : K → F)) = f := by
    ext y
    simp [Finset.sum_apply, Pi.single_apply, mul_ite]
  rw [← sum_eq]
  exact Submodule.sum_mem image fun x _ => image.smul_mem _ (indicator x)

/-- This is a dimension bound within the exact whole-space model. -/
theorem card_le_dimension [Module.Finite F C] (ev : C →ₗ[F] (K → F))
    (one : (1 : K → F) ∈ LinearMap.range ev)
    (closed : ∀ p q, p ∈ LinearMap.range ev → q ∈ LinearMap.range ev →
      p * q ∈ LinearMap.range ev)
    (separates : ∀ x y : K, x ≠ y → ∃ c : C, ev c x ≠ ev c y) :
    Fintype.card K ≤ Module.finrank F C := by
  have h := ev.finrank_range_le
  rw [LinearMap.range_eq_top.mpr (eval_surjective ev one closed separates),
    finrank_top, Module.finrank_pi] at h
  exact h

section Sandwich

variable {A B R : Type*} [Fintype A] [Fintype B] [Semiring R]

def sandwichPhase (left : Matrix (Fin 1) A R) (right : Matrix B (Fin 1) R)
    (c : Matrix A B R) : R := (left * c * right) 0 0

private theorem sandwich_single [DecidableEq A] [DecidableEq B]
    (left : Matrix (Fin 1) A R) (right : Matrix B (Fin 1) R) (a : A) (b : B) (r : R) :
    sandwichPhase left right (Matrix.single a b r) = left 0 a * r * right b 0 := by
  unfold sandwichPhase
  rw [Matrix.mul_apply, Finset.sum_eq_single b]
  · rw [Matrix.mul_single_apply_same]
  · intro j _ hj
    rw [Matrix.mul_single_apply_of_ne r a b 0 j hj left, zero_mul]
  · simp

/-- Public elementary-matrix probes recover every entry of the seam. -/
theorem sandwich_seam_eq (left : Matrix (Fin 1) A R) (right : Matrix B (Fin 1) R)
    (seam : Matrix B A R) (a₀ : A) (b₀ : B)
    (hl : left 0 a₀ = 1) (hr : right b₀ 0 = 1)
    (correct : ∀ c d : Matrix A B R,
      sandwichPhase left right (c * seam * d) =
        sandwichPhase left right c * sandwichPhase left right d) :
    seam = right * left := by
  classical
  ext b a
  have h := correct (Matrix.single a₀ b 1) (Matrix.single a b₀ 1)
  simpa [sandwich_single, Matrix.mul_apply, Fin.sum_univ_one, hl, hr] using h

end Sandwich
end Mollu.FeatureClosure
