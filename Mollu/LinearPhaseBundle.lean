import Mathlib.Algebra.Order.Ring.Abs
import Mathlib.RingTheory.Coprime.Lemmas
import Mathlib.RingTheory.Int.Basic

namespace Mollu.LinearPhaseBundle

private theorem not_dvd_added_multiple {p k n : ℤ} (hk : ¬ p ∣ k) : ¬ p ∣ k + p * n := by
  intro hsum
  apply hk
  simpa using dvd_sub hsum (dvd_mul_right p n)

/-- An exact nonzero field read forces both divisibilities for a reduced carrier. -/
theorem field_divides_carrier (a d : ℤ) (p : ℕ) (u k n : ℤ)
    (_denominator_pos : 0 < d) (coprime : IsCoprime a d) (prime : p.Prime)
    (nonzero : ¬ (p : ℤ) ∣ k)
    (read : (p : ℤ) * u * a = d * (k + p * n)) :
    (p : ℤ) ∣ d ∧ d ∣ (p : ℤ) * u := by
  have intPrime : Prime (p : ℤ) := Nat.prime_iff_prime_int.mp prime
  have pProduct : (p : ℤ) ∣ d * (k + p * n) := by
    rw [← read]
    exact (dvd_mul_right (p : ℤ) u).mul_right a
  have carrierProduct : d ∣ (p : ℤ) * u * a := by
    rw [read]
    exact dvd_mul_right d (k + p * n)
  exact ⟨(intPrime.dvd_mul.mp pProduct).resolve_right (not_dvd_added_multiple nonzero),
    coprime.symm.dvd_of_dvd_mul_right carrierProduct⟩

private theorem nonzero_read_factor {a d : ℤ} {p : ℕ} {u k n : ℤ}
    (denominator_pos : 0 < d) (nonzero : ¬ (p : ℤ) ∣ k)
    (read : (p : ℤ) * u * a = d * (k + p * n)) : (p : ℤ) * u ≠ 0 := by
  intro hfactor
  have hz : d * (k + p * n) = 0 := by simp [← read, hfactor]
  have htail := (mul_eq_zero.mp hz).resolve_left (ne_of_gt denominator_pos)
  exact not_dvd_added_multiple nonzero (by rw [htail]; exact dvd_zero _)

/-- Two distinct fields force the full product as the minimum phase-noise multiplier. -/
theorem two_field_exact_read_lower_bound (a d : ℤ) (p q : ℕ)
    (u v k l n m : ℤ) (denominator_pos : 0 < d) (coprime : IsCoprime a d)
    (pPrime : p.Prime) (qPrime : q.Prime) (distinct : p ≠ q)
    (pNonzero : ¬ (p : ℤ) ∣ k) (qNonzero : ¬ (q : ℤ) ∣ l)
    (pRead : (p : ℤ) * u * a = d * (k + p * n))
    (qRead : (q : ℤ) * v * a = d * (l + q * m)) :
    (p : ℤ) * q ∣ d ∧ (p : ℤ) * q ≤ |(p : ℤ) * u| ∧
      (p : ℤ) * q ≤ |(q : ℤ) * v| := by
  obtain ⟨pCarrier, pFactor⟩ :=
    field_divides_carrier a d p u k n denominator_pos coprime pPrime pNonzero pRead
  obtain ⟨qCarrier, qFactor⟩ :=
    field_divides_carrier a d q v l m denominator_pos coprime qPrime qNonzero qRead
  have fieldCoprime : IsCoprime (p : ℤ) (q : ℤ) :=
    ((Nat.coprime_primes pPrime qPrime).mpr distinct).isCoprime
  have bundleCarrier := fieldCoprime.mul_dvd pCarrier qCarrier
  exact ⟨bundleCarrier,
    Int.le_abs_of_dvd (nonzero_read_factor denominator_pos pNonzero pRead)
      (bundleCarrier.trans pFactor),
    Int.le_abs_of_dvd (nonzero_read_factor denominator_pos qNonzero qRead)
      (bundleCarrier.trans qFactor)⟩

example : (3 : ℤ) * 5 ∣ 15 ∧ (3 : ℤ) * 5 ≤ |(3 : ℤ) * 5| ∧
    (3 : ℤ) * 5 ≤ |(5 : ℤ) * (-3)| :=
  two_field_exact_read_lower_bound 1 15 3 5 5 (-3) 1 (-1) 0 0
    (by decide) (by exact isCoprime_one_left) (by decide) (by decide) (by decide)
    (by decide) (by decide) (by decide) (by decide)

end Mollu.LinearPhaseBundle
