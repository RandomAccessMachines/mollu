import Mathlib.Data.Int.Basic
import Lean.Elab.Tactic.Omega

namespace Mollu.ProgressionPacking

/-- Interpret the low binary digits of an index as ternary digits. -/
def ternaryWord : ℕ → ℕ → ℕ
  | 0, _ => 0
  | depth + 1, index => index % 2 + 3 * ternaryWord depth (index / 2)

/-- Midpoint equality forces all three ternary words to agree. -/
theorem midpoint (d i j k : ℕ)
    (progression : ternaryWord d i + ternaryWord d j = 2 * ternaryWord d k) :
    ternaryWord d i = ternaryWord d k ∧ ternaryWord d j = ternaryWord d k := by
  induction d generalizing i j k with
  | zero => simp [ternaryWord]
  | succ depth ih =>
    simp only [ternaryWord] at progression ⊢
    have digits : i % 2 + j % 2 = 2 * (k % 2) := by omega
    have hi : i % 2 = k % 2 := by omega
    have hj : j % 2 = k % 2 := by omega
    have tail :
        ternaryWord depth (i / 2) + ternaryWord depth (j / 2) =
          2 * ternaryWord depth (k / 2) := by omega
    obtain ⟨hiTail, hjTail⟩ := ih (i / 2) (j / 2) (k / 2) tail
    rw [hi, hj, hiTail, hjTail]
    exact ⟨rfl, rfl⟩

/-- The open difference interval excludes every nonzero modulus wrap. -/
theorem target_of_residue (n stride cls target offset : ℤ)
    (modulus_pos : 0 < n) (stride_pos : 0 < stride)
    (cls_lower : 0 ≤ cls) (cls_upper : cls < stride)
    (target_lower : 0 ≤ target) (target_upper : target < stride)
    (difference_lower : -n < cls + stride * offset - target)
    (difference_upper : cls + stride * offset - target < n)
    (residue : (cls + stride * offset) % n = target) :
    cls = target ∧ offset = 0 := by
  have small : (cls + stride * offset - target).natAbs < n.natAbs := by
    omega
  have exponent_eq : cls + stride * offset = target :=
    Int.eq_of_mod_eq_of_natAbs_sub_lt_natAbs residue small
  have cls_eq : cls = target := by
    have reduced := congrArg (fun value : ℤ => value % stride) exponent_eq
    simpa only [Int.add_mul_emod_self_left, Int.emod_eq_of_lt cls_lower cls_upper,
      Int.emod_eq_of_lt target_lower target_upper] using reduced
  have stride_offset_zero : stride * offset = 0 := by omega
  exact ⟨cls_eq, (Int.mul_eq_zero.mp stride_offset_zero).resolve_left (by omega)⟩

example : ternaryWord 6 63 = 364 ∧ ternaryWord 6 127 = 364 := by decide

example (cls target offset : ℤ) (c : 0 ≤ cls ∧ cls < 10) (t : 0 ≤ target ∧ target < 10)
    (lo : -728 ≤ offset) (hi : offset ≤ 728) (residue : (cls + 10 * offset) % 8192 = target) :
    cls = target ∧ offset = 0 :=
  target_of_residue 8192 10 cls target offset (by decide) (by decide) c.1 c.2 t.1 t.2
    (by omega) (by omega) residue

example (cls target offset : ℤ) (c : 0 ≤ cls ∧ cls < 5) (t : 0 ≤ target ∧ target < 5)
    (lo : -728 ≤ offset) (hi : offset ≤ 728) (residue : (cls + 5 * offset) % 4096 = target) :
    cls = target ∧ offset = 0 :=
  target_of_residue 4096 5 cls target offset (by decide) (by decide) c.1 c.2 t.1 t.2
    (by omega) (by omega) residue

end Mollu.ProgressionPacking
