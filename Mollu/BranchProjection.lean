import Mollu.Parity
import Mathlib.Algebra.Group.Fin.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Algebra.Order.Group.Unbundled.Int
import Mathlib.Logic.Function.Iterate
import Mathlib.Tactic.Linarith

open Function

namespace Mollu.BranchProjection

open Mollu.Parity (mulPair)

section Quadratic

variable {S : Type*} [CommRing S]

/-- Evaluate the quadratic variable at a chosen element of the base ring. -/
def project (u : S) (p : S × S) : S := p.1 + u * p.2

def flip (p : S × S) : S × S := (p.1, -p.2)

theorem project_mul_iff (y u : S) :
    (∀ a b : S × S, project u (mulPair y a b) = project u a * project u b) ↔ u ^ 2 = y := by
  constructor
  · intro h
    simpa [project, mulPair, pow_two] using (h (0, 1) (0, 1)).symm
  · intro root a b
    rw [← root]
    simp only [project, mulPair]
    ring

theorem project_affine_phase (y u : S) (root : u ^ 2 = y) (b a s : S × S) :
    project u (b + mulPair y a s) = project u b + project u a * project u s := by
  have addition : ∀ p q : S × S, project u (p + q) = project u p + project u q := by
    intro p q
    change (p.1 + q.1) + u * (p.2 + q.2) = p.1 + u * p.2 + (q.1 + u * q.2)
    ring
  rw [addition, (project_mul_iff y u).2 root]

theorem flip_does_not_factor (u : S) (nonzero : (2 : S) * u ≠ 0) :
    ¬ ∃ f : S → S, ∀ p : S × S, f (project u p) = project u (flip p) := by
  rintro ⟨f, factor⟩
  have zero : f 0 = 0 := by simpa [project, flip] using factor (0, 0)
  have collision : f 0 = -u + u * (-1) := by
    simpa [project, flip] using factor (-u, 1)
  rw [zero] at collision
  apply nonzero
  calc
    2 * u = -(-u + u * (-1)) := by ring
    _ = 0 := by rw [← collision, neg_zero]

theorem flip_iterate_does_not_factor (u : S) (nonzero : (2 : S) * u ≠ 0)
    (action : S × S → S × S) (n : ℕ) (power_flip : action^[n] = flip) :
    ¬ ∃ f : S → S, ∀ p : S × S, f (project u p) = project u (action p) := by
  rintro ⟨f, factor⟩
  have iterate (k : ℕ) (p : S × S) :
      f^[k] (project u p) = project u (action^[k] p) := by
    induction k with
    | zero => rfl
    | succ k previous =>
        simp only [Function.iterate_succ_apply', previous, factor]
  apply flip_does_not_factor u nonzero
  exact ⟨f^[n], fun p => by simpa only [power_flip] using iterate n p⟩

end Quadratic

section Negacyclic

variable {h : ℕ} [NeZero h]

private def signedOdd (odd : Fin h → ℤ) (i : Fin h) : ℤ :=
  if i = 0 then odd (-i) else -odd (-i)

/-- The Y coefficient of a lift square at degree 2h, written by parity. -/
def squareCoeffOne (even odd : Fin h → ℤ) : ℤ :=
  2 * ∑ i, even i * signedOdd odd i

private theorem signed_odd_energy (odd : Fin h → ℤ) :
    (∑ i, signedOdd odd i ^ 2) = ∑ i, odd i ^ 2 := by
  have permutation : Function.Bijective (fun i : Fin h => -i) :=
    (show Function.Involutive (fun i : Fin h => -i) from fun i => neg_neg i).bijective
  calc
    _ = ∑ i : Fin h, odd (-i) ^ 2 := by
      apply Finset.sum_congr rfl
      intro i _
      unfold signedOdd
      split <;> simp
    _ = _ := permutation.sum_comp (fun i => odd i ^ 2)

private theorem two_abs_mul_le (a b : ℤ) : 2 * |a * b| ≤ a ^ 2 + b ^ 2 := by
  rw [abs_mul]
  nlinarith [sq_nonneg (|a| - |b|), sq_abs a, sq_abs b]

/-- Any integer lift of a root of Y at even negacyclic degree has this energy bound. -/
theorem square_root_energy (q : ℤ) (positive : 0 < q) (even odd : Fin h → ℤ)
    (root : q ∣ squareCoeffOne even odd - 1) :
    q - 1 ≤ ∑ i, (even i ^ 2 + odd i ^ 2) := by
  have nonzero : squareCoeffOne even odd - 1 ≠ 0 := by
    unfold squareCoeffOne
    omega
  obtain ⟨k, hk⟩ := root
  have k_nonzero : k ≠ 0 := by
    intro zero
    exact nonzero (by simpa [zero] using hk)
  have lower : q ≤ |squareCoeffOne even odd - 1| := by
    rw [hk, abs_mul, abs_of_pos positive]
    simpa using mul_le_mul_of_nonneg_left (Int.one_le_abs k_nonzero) positive.le
  have shift : |squareCoeffOne even odd - 1| ≤ |squareCoeffOne even odd| + 1 := by
    simpa [sub_eq_add_neg] using abs_add_le (squareCoeffOne even odd) (-1)
  have upper : |squareCoeffOne even odd| ≤ ∑ i, (even i ^ 2 + odd i ^ 2) := by
    calc
      _ = 2 * |∑ i, even i * signedOdd odd i| := by simp [squareCoeffOne, abs_mul]
      _ ≤ 2 * ∑ i, |even i * signedOdd odd i| :=
        mul_le_mul_of_nonneg_left (Finset.abs_sum_le_sum_abs _ _) (by decide)
      _ ≤ ∑ i, (even i ^ 2 + signedOdd odd i ^ 2) := by
        rw [Finset.mul_sum]
        exact Finset.sum_le_sum fun i _ => two_abs_mul_le (even i) (signedOdd odd i)
      _ = _ := by simp only [Finset.sum_add_distrib, signed_odd_energy]
  omega

end Negacyclic
end Mollu.BranchProjection
