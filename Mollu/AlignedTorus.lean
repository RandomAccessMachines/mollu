import Mollu.ProgressionPacking
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Data.Int.ModEq
import Mathlib.Data.Real.Basic
import Mathlib.Data.ZMod.Basic
import Mathlib.LinearAlgebra.Dimension.Finite
import Mathlib.RingTheory.Coprime.Basic
import Mathlib.Tactic.Abel
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring

namespace Mollu.AlignedTorus

open scoped BigOperators

private theorem scaleLift (q t k r m e u d : ℤ)
    (alignment : q = k * t + r) (lift : t * u = m + t * e + q * d) :
    (-r) * u = k * m - r * e + q * (k * d - u + e) := by
  calc
    (-r) * u = k * (t * u) - q * u := by rw [alignment]; ring
    _ = k * m - r * e + q * (k * d - u + e) := by rw [lift, alignment]; ring

/-- Multiplying the physical phase by the negative remainder aligns its message. -/
theorem coefficient_alignment (q t k r m e u d : ℤ)
    (alignment : q = k * t + r) (lift : t * u = m + t * e + q * d) :
    t * ((-r) * u) - q * m ≡ -r * (t * e + m) [ZMOD q * t] := by
  apply Int.modEq_iff_dvd.mpr
  refine ⟨-(k * d - u + e), ?_⟩
  rw [scaleLift q t k r m e u d alignment lift, alignment]
  ring

/-- Remove an integer turn before comparing the aligned phase with the ideal value. -/
theorem coefficient_torus_displacement (q t k r m e u d : ℤ) (E M : ℝ)
    (hq : 0 < q) (ht : 0 < t) (alignment : q = k * t + r)
    (lift : t * u = m + t * e + q * d) (noise : |(e : ℝ)| ≤ E) (signal : |(m : ℝ)| ≤ M) :
    (-(r : ℝ) * u) / q - (m : ℝ) / t - (k * d - u + e : ℤ) =
      -(r : ℝ) * ((e : ℝ) + (m : ℝ) / t) / q ∧
    |(-(r : ℝ) * u) / q - (m : ℝ) / t - (k * d - u + e : ℤ)| ≤
      |(r : ℝ)| / q * (E + M / t) := by
  have hq' : 0 < (q : ℝ) := by exact_mod_cast hq
  have ht' : 0 < (t : ℝ) := by exact_mod_cast ht
  have lift' : -(r : ℝ) * u = k * (m : ℝ) - r * (e : ℝ) + q * (k * d - u + e : ℤ) := by
    exact_mod_cast scaleLift q t k r m e u d alignment lift
  have alignment' : (q : ℝ) = k * (t : ℝ) + r := by exact_mod_cast alignment
  have exactShift : (-(r : ℝ) * u) / q - (m : ℝ) / t - (k * d - u + e : ℤ) =
      -(r : ℝ) * ((e : ℝ) + (m : ℝ) / t) / q := by
    rw [lift']
    field_simp [ne_of_gt hq', ne_of_gt ht']
    rw [alignment']
    ring
  refine ⟨exactShift, ?_⟩
  rw [exactShift, abs_div, abs_mul, abs_neg, abs_of_pos hq']
  have inner : |(e : ℝ) + (m : ℝ) / t| ≤ E + M / t := by
    refine (abs_add_le _ _).trans (add_le_add noise ?_)
    rw [abs_div, abs_of_pos ht']
    exact div_le_div_of_nonneg_right signal ht'.le
  calc
    _ ≤ |(r : ℝ)| * (E + M / t) / q :=
      div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_left inner (abs_nonneg (r : ℝ))) hq'.le
    _ = _ := by ring

/-- The readout coefficient selects exactly the matching terms of one dot. -/
theorem dot_target_term (depth i j k x y : ℕ) (hx : x < 8) (hy : y < 8)
    (position :
      8 * ((ProgressionPacking.ternaryWord depth i : ℤ) + ProgressionPacking.ternaryWord depth j) + x + 7 - y =
        16 * (ProgressionPacking.ternaryWord depth k : ℤ) + 7) :
    x = y ∧ ProgressionPacking.ternaryWord depth i = ProgressionPacking.ternaryWord depth k ∧
      ProgressionPacking.ternaryWord depth j = ProgressionPacking.ternaryWord depth k := by
  have equal : x = y := by omega
  have midpoint : ProgressionPacking.ternaryWord depth i + ProgressionPacking.ternaryWord depth j =
      2 * ProgressionPacking.ternaryWord depth k := by omega
  exact ⟨equal, ProgressionPacking.midpoint depth i j k midpoint⟩

/-- A remainder divisible by the trace multiplier gives integer phase alignment. -/
theorem trace_alignment (q t k h r m e u d : ℤ) (coprime : IsCoprime t q)
    (alignment : q = k * t + h * r) (lift : t * u = h * m + t * e + q * d) :
    (-r) * u ≡ k * m - r * e [ZMOD q] := by
  apply Int.modEq_iff_dvd.mpr
  apply coprime.symm.dvd_of_dvd_mul_left
  refine ⟨m + r * d, ?_⟩
  calc
    t * (k * m - r * e - (-r) * u) = k * t * m - r * t * e + r * (t * u) := by ring
    _ = q * (m + r * d) := by rw [lift, alignment]; ring

/-- Move weights inside each endomorphism, then share the outer trace branch. -/
theorem fuse_trace4 {R I : Type*} [Semiring R] [Fintype I] (g h : R →+* R)
    (x w a b c d : I → R) (ha : ∀ j, a j = w j) (hb : ∀ j, g (b j) = w j)
    (hc : ∀ j, h (c j) = w j) (hd : ∀ j, h (g (d j)) = w j) :
    (∑ j, w j * (x j + g (x j) + h (x j) + h (g (x j)))) =
      (∑ j, a j * x j) + g (∑ j, b j * x j) +
        h ((∑ j, c j * x j) + g (∑ j, d j * x j)) := by
  simp only [map_add, map_sum, map_mul, ha, hb, hc, hd, mul_add, Finset.sum_add_distrib, add_assoc]

/-- The lifted phase of a centered two-component ciphertext has a bounded carry. -/
theorem centered_raise_carry (q w z r k : ℤ) (hq : 0 < q) (hw : 0 ≤ w)
    (phase : z = r + q * k)
    (liftBound : 2 * |z| ≤ (w + 1) * (q - 1)) (residueBound : 2 * |r| ≤ q - 1) :
    2 * |k| ≤ w + 1 := by
  have gap : q * k = z - r := by omega
  have bound : 2 * |z - r| ≤ (w + 2) * (q - 1) := calc
    _ ≤ 2 * |z| + 2 * |r| := by have triangle := abs_sub z r; omega
    _ ≤ (w + 1) * (q - 1) + (q - 1) := add_le_add liftBound residueBound
    _ = _ := by ring
  have strict : (2 * |k|) * q < (w + 2) * q := calc
    _ = 2 * |q * k| := by rw [abs_mul, abs_of_pos hq]; ring
    _ = 2 * |z - r| := by rw [gap]
    _ ≤ (w + 2) * (q - 1) := bound
    _ < _ := mul_lt_mul_of_pos_left (by omega) (by omega)
  have hi := lt_of_mul_lt_mul_right strict (le_of_lt hq)
  omega

/-- The same carry bound permits the extra unit of magnitude at the sparse lift's body midpoint. -/
theorem sparse_raise_carry (q w z r k : ℤ) (hq : 0 < q) (hw : 0 < w)
    (phase : z = r + q * k)
    (liftBound : 2 * |z| ≤ (w + 1) * (q - 1) + 2)
    (residueBound : 2 * |r| ≤ q - 1) :
    2 * |k| ≤ w + 1 := by
  have gap : q * k = z - r := by omega
  have bound : 2 * |z - r| ≤ (w + 2) * q - w := calc
    _ ≤ 2 * |z| + 2 * |r| := by have triangle := abs_sub z r; omega
    _ ≤ (w + 1) * (q - 1) + 2 + (q - 1) := add_le_add liftBound residueBound
    _ = (w + 2) * q - w := by ring
  have strict : (2 * |k|) * q < (w + 2) * q := calc
    _ = 2 * |q * k| := by rw [abs_mul, abs_of_pos hq]; ring
    _ = 2 * |z - r| := by rw [gap]
    _ ≤ (w + 2) * q - w := bound
    _ < _ := by omega
  have hi := lt_of_mul_lt_mul_right strict (le_of_lt hq)
  omega

/-- The second modulus reads the carry via the inverse of the base prime. -/
theorem carry_second_limb (q p z r k i : ℤ) (phase : z = r + q * k)
    (inverse : i * q ≡ 1 [ZMOD p]) : i * (z - r) ≡ k [ZMOD p] := calc
  _ = (i * q) * k := by rw [phase]; ring
  _ ≡ 1 * k [ZMOD p] := inverse.mul_right k
  _ = k := one_mul k

/-- The fixed-row three-residue combination has trivial kernel at the probe. -/
theorem projected_three_sum_kernel {F V : Type*} [Field F] [AddCommGroup V] [Module F V]
    (a : V →ₗ[F] V) (v : V) (scale : F) (cycle : ((a : V → V)^[16]) v = scale • v)
    (nontrivial : scale ^ 3 ≠ 1) (kernel : v + a v + a (a v) = 0) : v = 0 := by
  have advance := congrArg (fun z => a z) kernel
  simp only [map_add, map_zero] at advance
  have h3 : a (a (a v)) = v := by
    calc
      _ = (a v + a (a v) + a (a (a v))) - (a v + a (a v)) := by abel
      _ = (v + a v + a (a v)) - (a v + a (a v)) := by rw [advance, kernel]
      _ = v := by abel
  have period : ((a : V → V)^[3]) v = v := by
    rw [show (3 : ℕ) = 1 + (1 + 1) by decide]
    simp only [Function.iterate_add_apply, Function.iterate_one]
    exact h3
  have rotation : ((a : V → V)^[16]) v = a v := by
    rw [show (16 : ℕ) = 1 + (3 + (3 + (3 + (3 + 3)))) by decide]
    simp only [Function.iterate_add_apply, Function.iterate_one, period]
  have scalar : a v = scale • v := rotation.symm.trans cycle
  have cube : (scale ^ 3) • v = v := by
    calc
      _ = a (a (a v)) := by
        simp only [scalar, map_smul, smul_smul, pow_succ, pow_zero, one_mul]
      _ = v := h3
  have residue : (scale ^ 3 - 1) • v = 0 := by simp [sub_smul, cube]
  exact (smul_eq_zero.mp residue).resolve_left (sub_ne_zero.mpr nontrivial)

/-- Decoding the ordinary tagged product exposes its second centering quotient. -/
theorem tagged_product_carry (t : ℕ) (q m stride j d u k : ℤ) (s : (ZMod t)ˣ)
    (alignment : m * stride + 1 = (t : ℤ))
    (tag : (s : ZMod t) = -(q : ZMod t) * (m : ZMod t)) :
    (↑s⁻¹ : ZMod t) * (↑((t * u - q * (m * j)) * d - q * k) : ZMod t) =
      (↑(j * d - stride * k) : ZMod t) := by
  have aligned : (m : ZMod t) * (stride : ZMod t) + 1 = 0 := by
    simpa using congrArg (fun a : ℤ => (a : ZMod t)) alignment
  have inverseStride : (m : ZMod t) * (stride : ZMod t) = -1 :=
    eq_neg_of_add_eq_zero_left aligned
  have scaledStride : (s : ZMod t) * (stride : ZMod t) = (q : ZMod t) := by
    rw [tag, mul_assoc, inverseStride]
    ring
  have product : (↑((t * u - q * (m * j)) * d - q * k) : ZMod t) =
      (s : ZMod t) * (↑(j * d - stride * k) : ZMod t) := by
    push_cast
    calc
      _ = (s : ZMod t) * ((j : ZMod t) * (d : ZMod t)) - (q : ZMod t) * (k : ZMod t) := by
        rw [ZMod.natCast_self, tag]
        ring
      _ = _ := by rw [← scaledStride]; ring
  rw [product, ← mul_assoc]
  simp

end Mollu.AlignedTorus
