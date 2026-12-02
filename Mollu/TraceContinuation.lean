import Mollu.Parity
import Mathlib.LinearAlgebra.Prod

namespace Mollu.TraceContinuation

open scoped BigOperators

/-- A base-linear projection commutes with evaluation at the base-ring secret. -/
theorem project_phase {R A J : Type*} [CommRing R] [AddCommMonoid A] [Module R A]
    [Fintype J] (project : A →ₗ[R] R) (s : R) (power : J → ℕ) (coeff : J → A) :
    project (∑ j, s ^ (power j) • coeff j) = ∑ j, s ^ (power j) * project (coeff j) := by
  simp only [map_sum, map_smul, smul_eq_mul]

/-- Direct weighted contraction gives the three coefficients of the clean quadratic phase. -/
theorem contract_square_phase {R J : Type*} [CommRing R] [Fintype J]
    (body mask linear quadratic : J → R) (bias s : R) :
    (bias + ∑ j, (linear j * body j + quadratic j * body j ^ 2)) +
      (∑ j, (linear j * mask j + 2 * quadratic j * body j * mask j)) * s +
      (∑ j, quadratic j * mask j ^ 2) * s ^ 2 =
    bias + ∑ j, (linear j * (body j + mask j * s) + quadratic j * (body j + mask j * s) ^ 2) := by
  simp only [Finset.sum_mul, add_assoc, ← Finset.sum_add_distrib]
  congr 1
  apply Finset.sum_congr rfl
  intro j _
  ring

/-- Commutation with right multiplication by every secret forces a unital projection to be the identity. -/
theorem full_secret_projection {A : Type*} [Monoid A] (project : A → A)
    (unital : project 1 = 1) (commutes : ∀ a s, project (a * s) = project a * s) (a : A) :
    project a = a := by
  simpa [unital] using commutes 1 a

example (coeff : Fin 5 → ℤ × ℤ) (s : ℤ) :
    (∑ j : Fin 5, s ^ j.val • coeff j).1 = ∑ j : Fin 5, s ^ j.val * (coeff j).1 :=
  project_phase (LinearMap.fst ℤ ℤ ℤ) s Fin.val coeff

example :
    let body : Fin 2 → ℤ := ![2, 5]
    let mask : Fin 2 → ℤ := ![3, 7]
    let linear : Fin 2 → ℤ := ![4, -1]
    let quadratic : Fin 2 → ℤ := ![2, 3]
    (11 + ∑ j, (linear j * body j + quadratic j * body j ^ 2)) +
      (∑ j, (linear j * mask j + 2 * quadratic j * body j * mask j)) * 2 +
      (∑ j, quadratic j * mask j ^ 2) * 2 ^ 2 = 1235 := by
  decide

-- In the extension with X² = −1, multiplication by the secret X sends mask X to −1.
-- Projecting the mask onto grade zero first instead gives zero.
example :
    let x : ZMod 257 × ZMod 257 := (0, 1)
    let project : (ZMod 257 × ZMod 257) → (ZMod 257 × ZMod 257) := fun z => (z.1, 0)
    project (Mollu.Parity.mulPair (-1) x x) ≠ Mollu.Parity.mulPair (-1) (project x) x := by
  decide

end Mollu.TraceContinuation
