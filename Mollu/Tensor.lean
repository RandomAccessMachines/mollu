import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Data.Int.ModEq
import Mathlib.Data.Matrix.Mul

namespace Mollu.Tensor

variable {M N R : Type*} [Semiring R] {d : ℕ}

/-- For the Z-axis exponents j-k with j,k < d, the coefficient of Z⁰ in a
    reduction by Z^d = unit can only come from equal indices. -/
theorem sub_mod_zero_iff (j k : Fin d) :
    ((j.val : ℤ) - (k.val : ℤ)) % (d : ℤ) = 0 ↔ j = k := by
  constructor
  · intro h
    have div : (d : ℤ) ∣ ((j.val : ℤ) - (k.val : ℤ)) :=
      Int.dvd_of_emod_eq_zero h
    have residues := Int.modEq_iff_dvd.mpr div
    have hj : (j.val : ℤ) % (d : ℤ) = (j.val : ℤ) :=
      Int.emod_eq_of_lt (by omega) (by exact_mod_cast j.isLt)
    have hk : (k.val : ℤ) % (d : ℤ) = (k.val : ℤ) :=
      Int.emod_eq_of_lt (by omega) (by exact_mod_cast k.isLt)
    change (k.val : ℤ) % (d : ℤ) = (j.val : ℤ) % (d : ℤ) at residues
    rw [hj, hk] at residues
    apply Fin.ext
    omega
  · rintro rfl
    simp

/-- The right array is reindexed on its output axis. Column v retains its
    original index and represents Z⁻ᵛ. This computes only the constant projection. -/
def constantCoeff (a : Matrix M (Fin d) R) (b : Matrix N (Fin d) R) : Matrix M N R :=
  fun i j => ∑ u : Fin d, ∑ v : Fin d,
    if ((u.val : ℤ) - (v.val : ℤ)) % (d : ℤ) = 0 then a i u * b j v else 0

/-- Coefficient computation in Gentry–Lee's shared-axis trace, once the
    reciprocal-axis coefficients are expressed in the chosen basis. -/
theorem constantCoeff_eq_matmul (a : Matrix M (Fin d) R) (b : Matrix N (Fin d) R) :
    constantCoeff a b = a * b.transpose := by
  ext i j
  simp only [constantCoeff, Matrix.mul_apply, Matrix.transpose_apply, sub_mod_zero_iff]
  refine Finset.sum_congr rfl ?_
  intro u _
  simp [Finset.sum_ite_eq]

end Mollu.Tensor
