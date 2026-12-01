import Mollu.BranchProjection
import Mathlib.Data.ZMod.Basic

namespace Mollu.NegacyclicLift

open Mollu.BranchProjection (squareCoeffOne square_root_energy)

variable {R : Type*} [CommRing R] {h : ℕ} [NeZero h]

/-- Contribution of a monomial of exponent at most 2n−2 to Y after folding by Y^n=−1. -/
private def foldAtOne (degree exponent : ℕ) (term : R) : R :=
  if exponent = 1 then term else if exponent = degree + 1 then -term else 0

private def cross (even odd : Fin h → R) (i j : Fin h) : R :=
  foldAtOne (2 * h) (2 * i.val + 2 * j.val + 1) (even i * odd j)

/-- Coefficient one of a squared degree-2h representative by full convolution. -/
def foldedSquareOne (even odd : Fin h → R) : R :=
  ∑ i : Fin h, ∑ j : Fin h,
    (foldAtOne (2 * h) (2 * i.val + 2 * j.val) (even i * even j) +
    cross even odd i j + cross odd even i j +
    foldAtOne (2 * h) (2 * i.val + 2 * j.val + 2) (odd i * odd j))

private theorem reflection (i j : Fin h) (sums : i.val + j.val = 0 ∨ i.val + j.val = h) :
    j = -i := by
  apply Fin.ext
  rw [Fin.val_neg]
  split
  · rename_i zero
    subst i
    have upper := j.isLt
    simp only [Fin.val_zero, zero_add] at sums
    omega
  · rename_i nonzero
    have positive := Fin.val_ne_zero_iff.mpr nonzero
    omega

private theorem cross_sum (even odd : Fin h → R) (i : Fin h) :
    (∑ j : Fin h, cross even odd i j) =
      even i * (if i = 0 then odd (-i) else -odd (-i)) := by
  rw [Finset.sum_eq_single (-i)]
  · by_cases zero : i = 0
    · subst i
      simp [cross, foldAtOne]
    · have values := Fin.val_neg i
      rw [if_neg zero] at values
      have exponent : 2 * i.val + 2 * (-i).val + 1 = 2 * h + 1 := by omega
      have not_one : 2 * h + 1 ≠ 1 := by
        have positive := i.isLt
        omega
      unfold cross foldAtOne
      rw [exponent, if_neg not_one, if_pos rfl, if_neg zero, mul_neg]
  · intro j _ different
    have not_one : 2 * i.val + 2 * j.val + 1 ≠ 1 := by
      intro sum
      exact different (reflection i j (Or.inl (by omega)))
    have not_fold : 2 * i.val + 2 * j.val + 1 ≠ 2 * h + 1 := by
      intro sum
      exact different (reflection i j (Or.inr (by omega)))
    unfold cross foldAtOne
    rw [if_neg not_one, if_neg not_fold]
  · simp

private theorem folded_eq (even odd : Fin h → R) :
    foldedSquareOne even odd = 2 * ∑ i, even i * (if i = 0 then odd (-i) else -odd (-i)) := by
  have even_zero (i j : Fin h) :
      foldAtOne (2 * h) (2 * i.val + 2 * j.val) (even i * even j) = 0 := by
    unfold foldAtOne
    rw [if_neg (by omega), if_neg (by omega)]
  have odd_zero (i j : Fin h) :
      foldAtOne (2 * h) (2 * i.val + 2 * j.val + 2) (odd i * odd j) = 0 := by
    unfold foldAtOne
    rw [if_neg (by omega), if_neg (by omega)]
  have cross_symmetry : (∑ i, ∑ j, cross odd even i j) = ∑ i, ∑ j, cross even odd i j := by
    rw [Finset.sum_comm]
    apply Finset.sum_congr rfl
    intro i _
    apply Finset.sum_congr rfl
    intro j _
    simp [cross, Nat.add_comm, mul_comm]
  simp only [foldedSquareOne, even_zero, odd_zero, zero_add, add_zero, Finset.sum_add_distrib]
  rw [cross_symmetry, two_mul]
  congr 1 <;> exact Finset.sum_congr rfl (fun i _ => cross_sum even odd i)

theorem folded_square_coeff_one (even odd : Fin h → ℤ) :
    foldedSquareOne even odd = squareCoeffOne even odd :=
  folded_eq even odd

private theorem cast_fold (q degree exponent : ℕ) (term : ℤ) :
    (↑(foldAtOne degree exponent term) : ZMod q) = foldAtOne degree exponent (term : ZMod q) := by
  by_cases one : exponent = 1 <;> by_cases wrap : exponent = degree + 1 <;>
    simp [foldAtOne, one, wrap]

theorem energy_of_modular_square_coeff_one (q : ℕ) (positive : 0 < q) (even odd : Fin h → ℤ)
    (root : foldedSquareOne (fun i => (even i : ZMod q)) (fun i => (odd i : ZMod q)) = 1) :
    (q : ℤ) - 1 ≤ ∑ i, (even i ^ 2 + odd i ^ 2) := by
  have cast_folded : (↑(foldedSquareOne even odd) : ZMod q) =
      foldedSquareOne (fun i => (even i : ZMod q)) (fun i => (odd i : ZMod q)) := by
    simp [foldedSquareOne, cross, cast_fold]
  have divides : (q : ℤ) ∣ squareCoeffOne even odd - 1 := by
    apply (ZMod.intCast_zmod_eq_zero_iff_dvd _ _).mp
    rw [Int.cast_sub, Int.cast_one, ← folded_square_coeff_one, cast_folded, root, sub_self]
  exact square_root_energy (q : ℤ) (by exact_mod_cast positive) even odd divides

end Mollu.NegacyclicLift
