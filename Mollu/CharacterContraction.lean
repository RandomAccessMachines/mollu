import Mathlib.Algebra.BigOperators.Fin
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Ring.GeomSum
import Mathlib.GroupTheory.OrderOfElement
import Mathlib.Tactic.FinCases
import Mathlib.Tactic.Ring

namespace Mollu.CharacterContraction

open scoped BigOperators

variable {F : Type*} [Field F]

/-- Four successive native head rotations on the value of the monomial. -/
def orbit (x₀ i : F) (h : Fin 4) : F := x₀ * i ^ h.val

/-- Summation along a quarter-turn orbit pairs each character with its inverse. -/
theorem quarter_turn_orthogonality (x₀ i : F) (base_nonzero : x₀ ≠ 0)
    (quarter_turn : i ^ 2 = -1) (four_nonzero : (4 : F) ≠ 0) (j k : Fin 4) :
    (∑ h : Fin 4, orbit x₀ i h ^ j.val / orbit x₀ i h ^ k.val) =
      if j = k then 4 else 0 := by
  have root_nonzero : i ≠ 0 := by
    intro hi
    simp [hi] at quarter_turn
  by_cases same : j = k
  · subst k
    simp [orbit, base_nonzero, root_nonzero]
  have minus_one_ne_one : (-1 : F) ≠ 1 := by
    intro h
    have two_zero : (2 : F) = 0 := by
      calc
        (2 : F) = 1 - (-1) := by ring
        _ = 0 := by rw [h, sub_self]
    apply four_nonzero
    calc
      (4 : F) = (2 : F) * 2 := by ring
      _ = 0 := by simp [two_zero]
  have fourth : i ^ 4 = 1 := by
    change i ^ (2 * 2 : ℕ) = 1
    rw [pow_mul, quarter_turn]
    simp
  letI : Fact (Nat.Prime 2) := ⟨Nat.prime_two⟩
  have order_four : orderOf i = 4 :=
    orderOf_eq_prime_pow (p := 2) (n := 1) (quarter_turn ▸ minus_one_ne_one) fourth
  let r := i ^ j.val / i ^ k.val
  have r_fourth : r ^ 4 = 1 := by
    dsimp [r]
    rw [div_pow, pow_right_comm i j.val, pow_right_comm i k.val, fourth, one_pow, one_pow]
    exact one_div_one
  have r_ne_one : r ≠ 1 := by
    intro h
    have eq_pow := (div_eq_one_iff_eq (pow_ne_zero k.val root_nonzero)).mp h
    have hj : j.val ∈ Set.Iio (orderOf i) := by rw [Set.mem_Iio, order_four]; exact j.isLt
    have hk : k.val ∈ Set.Iio (orderOf i) := by rw [Set.mem_Iio, order_four]; exact k.isLt
    exact same (Fin.ext (pow_injOn_Iio_orderOf hj hk eq_pow))
  have sum_zero : (∑ h : Fin 4, r ^ h.val) = 0 := by
    rw [Fin.sum_univ_eq_sum_range]
    have h := geom_sum_mul r 4
    rw [r_fourth, sub_self] at h
    exact (mul_eq_zero.mp h).resolve_right (sub_ne_zero.mpr r_ne_one)
  have factor (h : Fin 4) : orbit x₀ i h ^ j.val / orbit x₀ i h ^ k.val =
      (x₀ ^ j.val / x₀ ^ k.val) * r ^ h.val := by
    simp only [orbit, r, mul_pow, mul_div_mul_comm, pow_right_comm i h.val, div_pow]
  simp_rw [if_neg same, factor, ← Finset.mul_sum, sum_zero, mul_zero]

/-- Normalized head-orbit summation implements the four-term contraction. -/
theorem trace_pairing (x₀ i : F) (base_nonzero : x₀ ≠ 0) (quarter_turn : i ^ 2 = -1)
    (four_nonzero : (4 : F) ≠ 0) (a b : Fin 4 → F) :
    (∑ h : Fin 4, (∑ j : Fin 4, orbit x₀ i h ^ j.val * a j) *
      ((4 : F)⁻¹ * ∑ k : Fin 4, b k / orbit x₀ i h ^ k.val)) =
      ∑ j : Fin 4, a j * b j := by
  calc
    _ = ∑ h : Fin 4, (4 : F)⁻¹ * ∑ j : Fin 4, ∑ k : Fin 4,
        (a j * b k) * (orbit x₀ i h ^ j.val / orbit x₀ i h ^ k.val) := by
      apply Finset.sum_congr rfl
      intro h _
      rw [mul_left_comm, Finset.sum_mul_sum]
      congr 1
      apply Finset.sum_congr rfl
      intro j _
      apply Finset.sum_congr rfl
      intro k _
      simp only [div_eq_mul_inv]
      ring
    _ = (4 : F)⁻¹ * ∑ j : Fin 4, ∑ k : Fin 4, (a j * b k) *
        (∑ h : Fin 4, orbit x₀ i h ^ j.val / orbit x₀ i h ^ k.val) := by
      rw [← Finset.mul_sum]
      congr 1
      rw [Finset.sum_comm]
      apply Finset.sum_congr rfl
      intro j _
      rw [Finset.sum_comm]
      simp only [Finset.mul_sum]
    _ = _ := by
      simp_rw [quarter_turn_orthogonality x₀ i base_nonzero quarter_turn four_nonzero,
        mul_ite, mul_zero, Finset.sum_ite_eq, Finset.mem_univ, if_true]
      rw [← Finset.sum_mul, mul_comm _ (4 : F), ← mul_assoc, inv_mul_cancel₀ four_nonzero,
        one_mul]

set_option maxRecDepth 4096 in
set_option exponentiation.threshold 2048 in
/-- Native column rotations of a head orbit, in the pinned `2N = 32768` group. -/
theorem b150_rotation_exponent (h : Fin 4) :
    (5 : ℕ) ^ (2048 * h.val) % 32768 = (1 + 24576 * h.val) % 32768 := by
  rw [pow_mul, Nat.pow_mod]
  have base : (5 : ℕ) ^ 2048 % 32768 = 24577 := by decide
  rw [base]
  fin_cases h <;> decide

/-- Every odd slot exponent gives the required orbit from a primitive root. -/
theorem b150_slot_orbit (ψ : F) (half_power : ψ ^ 16384 = -1) (e : ℕ) (odd : Odd e) :
    ψ ^ e ≠ 0 ∧ (ψ ^ (e * 24576)) ^ 2 = -1 ∧
      ∀ h : Fin 4, ψ ^ (e * 5 ^ (2048 * h.val)) = orbit (ψ ^ e) (ψ ^ (e * 24576)) h := by
  have nz : ψ ≠ 0 := by
    intro h
    simp [h] at half_power
  refine ⟨pow_ne_zero e nz, ?_, ?_⟩
  · have exp : (e * 24576) * 2 = 16384 * (e * 3) := by ring
    rw [← pow_mul, exp, pow_mul, half_power]
    exact (odd.mul (by decide : Odd 3)).neg_one_pow
  · intro h
    have period : ψ ^ 32768 = 1 := by
      change ψ ^ (16384 * 2 : ℕ) = 1
      rw [pow_mul, half_power]
      simp
    have residue : 5 ^ (2048 * h.val) ≡ 1 + 24576 * h.val [MOD 32768] :=
      b150_rotation_exponent h
    have eqmod := (residue.mul_left e).of_dvd (orderOf_dvd_of_pow_eq_one period)
    calc
      _ = ψ ^ ((e * 5 ^ (2048 * h.val)) % orderOf ψ) := (pow_mod_orderOf ψ _).symm
      _ = ψ ^ ((e * (1 + 24576 * h.val)) % orderOf ψ) := congrArg (ψ ^ ·) eqmod
      _ = ψ ^ (e * (1 + 24576 * h.val)) := pow_mod_orderOf ψ _
      _ = _ := by rw [mul_add, mul_one, pow_add, ← mul_assoc, pow_mul]; rfl

end Mollu.CharacterContraction
