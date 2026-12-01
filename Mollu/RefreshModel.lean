import Mollu.Diagonal
import Mathlib.Analysis.Complex.Basic
import Mathlib.Data.Matrix.Mul

open scoped BigOperators Matrix

namespace Mollu.Diagonal

section Periodic

variable {G H R : Type*} [Fintype G] [Fintype H] [AddCommGroup G] [AddCommGroup H]
  [Semiring R]

def periodicLift [DecidableEq H] (π : H →+ G) (sectionMap : G → H)
    (a : Table G R) (k j : H) : R :=
  ∑ u : G, if sectionMap u = k then a u (π j) else 0

theorem periodicLift_apply [DecidableEq H] (π : H →+ G) (sectionMap : G → H)
    (rightInverse : Function.RightInverse sectionMap π) (a : Table G R) (x : G → R) (j : H) :
    apply (periodicLift π sectionMap a) (x ∘ π) j = apply a x (π j) := by
  simp only [apply, periodicLift, Function.comp_apply, Finset.sum_mul]
  rw [Finset.sum_comm]
  refine Finset.sum_congr rfl fun u _ => ?_
  calc
    (∑ k : H, (if sectionMap u = k then a u (π j) else 0) * x (π (j + k))) =
        (∑ k : H, if sectionMap u = k then a u (π j) * x (π (j + k)) else 0) := by
      refine Finset.sum_congr rfl fun k _ => ?_
      split <;> simp_all
    _ = a u (π j) * x (π j + u) := by simp [map_add, rightInverse u]

def foldOffsets [DecidableEq G] (π : H →+ G) (a : Table H R) (u : G) (j : H) : R :=
  ∑ k : H, if π k = u then a k j else 0

theorem foldOffsets_apply [DecidableEq G] (π : H →+ G) (a : Table H R) (x : G → R) (j : H) :
    apply a (x ∘ π) j = ∑ u : G, foldOffsets π a u j * x (π j + u) := by
  simp only [apply, Function.comp_apply, map_add, foldOffsets, Finset.sum_mul]
  rw [Finset.sum_comm]
  refine Finset.sum_congr rfl fun k _ => ?_
  calc
    a k j * x (π j + π k) =
        ∑ u : G, if π k = u then a k j * x (π j + u) else 0 := by simp
    _ = _ := by
      refine Finset.sum_congr rfl fun u _ => ?_
      split <;> simp_all

/-- A table can be collapsed on the periodic subspace exactly when its grouped
    rows agree over each fiber. -/
theorem same_periodic_row_iff [DecidableEq G] (π : H →+ G) (a : Table H R)
    {j j' : H} (same : π j = π j') :
    (∀ x : G → R, apply a (x ∘ π) j = apply a (x ∘ π) j') ↔
      ∀ u : G, foldOffsets π a u j = foldOffsets π a u j' := by
  constructor
  · intro preserves u
    let indicator (v : G) : R := if v = π j + u then 1 else 0
    have h := preserves indicator
    rw [foldOffsets_apply, foldOffsets_apply, ← same] at h
    simpa [indicator, mul_ite] using h
  · intro rowEq x
    rw [foldOffsets_apply, foldOffsets_apply, same]
    exact Finset.sum_congr rfl fun u _ => by rw [rowEq u]

end Periodic
end Mollu.Diagonal

namespace Mollu.RefreshModel

variable {I : Type*} [Fintype I] [DecidableEq I] {R : Type*} [NormedField R]

structure Segment (I R : Type*) where
  op : Matrix I I R
  error : I → R
  bound : I → ℝ

def suffix : List (Segment I R) → Matrix I I R
  | [] => 1
  | stage :: rest => suffix rest * stage.op

def run : List (Segment I R) → (I → R) → (I → R)
  | [], x => x
  | stage :: rest, x => run rest (stage.op *ᵥ x + stage.error)

def errors : List (Segment I R) → List (I → R)
  | [] => []
  | stage :: rest => (suffix rest *ᵥ stage.error) :: errors rest

theorem run_eq (stages : List (Segment I R)) (x : I → R) :
    run stages x = suffix stages *ᵥ x + (errors stages).sum := by
  induction stages generalizing x with
  | nil => simp [run, suffix, errors]
  | cons stage rest ih =>
      simp [run, suffix, errors, ih, Matrix.mulVec_add, ← Matrix.mulVec_mulVec, add_assoc]

theorem segmented_residual (stages : List (Segment I R)) (poly ideal evalError : I → R) :
    run stages (poly + evalError) - suffix stages *ᵥ ideal =
      suffix stages *ᵥ (poly - ideal) + suffix stages *ᵥ evalError + (errors stages).sum := by
  rw [run_eq, Matrix.mulVec_add, Matrix.mulVec_sub]
  abel

def rowBound (a : Matrix I I R) (bound : I → ℝ) (i : I) : ℝ :=
  ∑ j, ‖a i j‖ * bound j

def errorBounds : List (Segment I R) → List (I → ℝ)
  | [] => []
  | stage :: rest => rowBound (suffix rest) stage.bound :: errorBounds rest

omit [DecidableEq I] in
theorem mulVec_error_bound (a : Matrix I I R) (error : I → R) (bound : I → ℝ)
    (bounded : ∀ j, ‖error j‖ ≤ bound j) (i : I) :
    ‖(a *ᵥ error) i‖ ≤ rowBound a bound i := by
  unfold Matrix.mulVec dotProduct rowBound
  exact (norm_sum_le _ _).trans (Finset.sum_le_sum fun j _ =>
    (norm_mul_le _ _).trans (mul_le_mul_of_nonneg_left (bounded j) (norm_nonneg _)))

private theorem errors_le (stages : List (Segment I R))
    (bounded : ∀ s ∈ stages, ∀ j, ‖s.error j‖ ≤ s.bound j) (i : I) :
    ‖(errors stages).sum i‖ ≤ (errorBounds stages).sum i := by
  induction stages with
  | nil => simp [errors, errorBounds]
  | cons stage rest ih =>
      simp only [errors, errorBounds, List.sum_cons, Pi.add_apply]
      exact (norm_add_le _ _).trans (add_le_add
        (mulVec_error_bound _ _ _ (bounded stage (List.mem_cons_self ..)) i)
        (ih fun s h => bounded s (List.mem_cons_of_mem _ h)))

/-- Rowwise segmented error estimate, in particular for the complex numbers used in CKKS. -/
theorem segmented_error_le (stages : List (Segment I R)) (poly ideal evalError : I → R)
    (polyBound evalBound : I → ℝ)
    (polyBounded : ∀ j, ‖poly j - ideal j‖ ≤ polyBound j)
    (evalBounded : ∀ j, ‖evalError j‖ ≤ evalBound j)
    (bounded : ∀ s ∈ stages, ∀ j, ‖s.error j‖ ≤ s.bound j) (i : I) :
    ‖(run stages (poly + evalError) - suffix stages *ᵥ ideal) i‖ ≤
      rowBound (suffix stages) (polyBound + evalBound) i + (errorBounds stages).sum i := by
  rw [segmented_residual, ← Matrix.mulVec_add, Pi.add_apply]
  refine (norm_add_le _ _).trans (add_le_add (mulVec_error_bound _ _ _
    (fun j => (norm_add_le _ _).trans (add_le_add (polyBounded j) (evalBounded j))) i) ?_)
  exact errors_le stages bounded i

end Mollu.RefreshModel
