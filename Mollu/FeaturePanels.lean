import Lean.Elab.Tactic.Omega
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Group.Fin.Basic
import Mathlib.Algebra.Group.Units.Equiv
import Mathlib.Algebra.Ring.Defs
import Mathlib.Data.Complex.BigOperators
import Mathlib.Data.Fintype.Basic
import Mathlib.Tactic.Ring

namespace Mollu.FeaturePanels

open scoped BigOperators

/-- Query lanes vary fastest, followed by features and heads. -/
def slot (lanes features q f h : ℕ) : ℕ :=
  q + lanes * f + (lanes * features) * h

/-- A positive cyclic slot rotation by whole head blocks preserves the query and feature. -/
theorem head_rotation (lanes features heads q f h r : ℕ)
    (hq : q < lanes) (hf : f < features) (hh : h < heads) :
    (slot lanes features q f h + r * (lanes * features)) % (lanes * features * heads) =
      slot lanes features q f ((h + r) % heads) := by
  let block := lanes * features
  let offset := q + lanes * f
  have offsetBound : offset < block := by
    calc
      offset < lanes + lanes * f := Nat.add_lt_add_right hq _
      _ = lanes * (f + 1) := by rw [Nat.mul_add, Nat.mul_one, Nat.add_comm]
      _ ≤ block := Nat.mul_le_mul_left _ (by omega)
  have headBound : (h + r) % heads < heads := Nat.mod_lt _ (by omega)
  have rotatedBound : offset + block * ((h + r) % heads) < block * heads := by
    calc
      _ < block + block * ((h + r) % heads) := Nat.add_lt_add_right offsetBound _
      _ = block * (((h + r) % heads) + 1) := by rw [Nat.mul_add, Nat.mul_one, Nat.add_comm]
      _ ≤ block * heads := Nat.mul_le_mul_left _ (by omega)
  change (offset + block * h + r * block) % (block * heads) =
    offset + block * ((h + r) % heads)
  rw [Nat.mul_comm r block, Nat.add_assoc, ← Nat.mul_add]
  have split : offset + block * (h + r) =
      (offset + block * ((h + r) % heads)) + (block * heads) * ((h + r) / heads) := by
    calc
      _ = offset + block * ((h + r) % heads + heads * ((h + r) / heads)) :=
        congrArg (fun n => offset + block * n) (Nat.mod_add_div (h + r) heads).symm
      _ = _ := by rw [Nat.mul_add, ← Nat.mul_assoc, ← Nat.add_assoc offset]
  rw [split, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt rotatedBound]

/-- A feature shift across replicated head blocks preserves the query and wraps the feature. -/
theorem feature_rotation_mod_head_block (lanes features heads q f h r : ℕ)
    (hq : q < lanes) (hf : 0 < features) :
    ((slot lanes features q f h + r * lanes) % (lanes * features * heads)) %
        (lanes * features) = q + lanes * ((f + r) % features) := by
  let block := lanes * features
  have within : q + lanes * ((f + r) % features) < block := by
    calc
      q + lanes * ((f + r) % features) < lanes + lanes * ((f + r) % features) :=
        Nat.add_lt_add_right hq _
      _ = lanes * (((f + r) % features) + 1) := by rw [Nat.mul_add, Nat.mul_one, Nat.add_comm]
      _ ≤ block := Nat.mul_le_mul_left _ (Nat.succ_le_of_lt (Nat.mod_lt _ hf))
  have split : slot lanes features q f h + r * lanes =
      q + lanes * ((f + r) % features) + block * (h + (f + r) / features) := by
    calc
      slot lanes features q f h + r * lanes = q + lanes * (f + r) + block * h := by
        dsimp [slot, block]
        ring
      _ = q + lanes * (((f + r) % features) + features * ((f + r) / features)) + block * h :=
        congrArg (fun n => q + lanes * n + block * h) (Nat.mod_add_div (f + r) features).symm
      _ = _ := by
        dsimp [block]
        ring
  change ((slot lanes features q f h + r * lanes) % (block * heads)) % block = _
  rw [Nat.mod_mod_of_dvd _ (dvd_mul_right block heads), split, Nat.add_mul_mod_self_left,
    Nat.mod_eq_of_lt within]

/-- The ideal value contraction at a logical query and feature. -/
def idealFold {R : Type*} [CommSemiring R] {lanes features heads : ℕ}
    (gate : Fin lanes → Fin heads → R)
    (difference mean : Fin lanes → Fin features → Fin heads → R)
    (q : Fin lanes) (f : Fin features) : R :=
  ∑ h, (gate q h * difference q f h + mean q f h)

/-- A panel reads the shared gates and accumulates the cyclic head offsets. -/
def panelFold {R : Type*} [CommSemiring R] {lanes features heads panels panelFeatures : ℕ}
    (layout : Fin panels × Fin panelFeatures ≃ Fin features)
    (gate : Fin lanes → Fin heads → R)
    (difference mean : Fin lanes → Fin features → Fin heads → R)
    (q : Fin lanes) (f : Fin panels × Fin panelFeatures) (start : Fin heads) : R :=
  ∑ offset, (gate q (start + offset) * difference q (layout f) (start + offset) +
    mean q (layout f) (start + offset))

/-- The panel's cyclic head sum gives the ideal output at every head copy. -/
theorem panel_fold_eq_ideal {R : Type*} [CommSemiring R]
    {lanes features heads panels panelFeatures : ℕ}
    (layout : Fin panels × Fin panelFeatures ≃ Fin features)
    (gate : Fin lanes → Fin heads → R)
    (difference mean : Fin lanes → Fin features → Fin heads → R)
    (q : Fin lanes) (f : Fin panels × Fin panelFeatures) (start : Fin heads) :
    panelFold layout gate difference mean q f start = idealFold gate difference mean q (layout f) := by
  haveI : NeZero heads := ⟨Nat.ne_of_gt (Nat.zero_lt_of_lt start.isLt)⟩
  exact Equiv.sum_comp (Equiv.addLeft start)
    (fun h => gate q h * difference q (layout f) h + mean q (layout f) h)

/-- A Hermitian square sums the energies of both real features carried in each slot. -/
theorem paired_feature_energy {width : ℕ} (z : Fin width → ℂ) :
    (∑ f, z f * star (z f)) = ((∑ f, ((z f).re ^ 2 + (z f).im ^ 2) : ℝ) : ℂ) := by
  rw [Complex.ofReal_sum]
  apply Finset.sum_congr rfl
  intro f _
  apply Complex.ext
  · simp [Complex.mul_re, pow_two]
  · simp [Complex.mul_im, pow_two, mul_comm]

/-- Two real weights act independently on the paired components via one conjugate. -/
theorem paired_feature_weight (a b : ℝ) (z : ℂ) :
    ((((a + b) / 2 : ℝ) : ℂ) * z + (((a - b) / 2 : ℝ) : ℂ) * star z).re = a * z.re ∧
    ((((a + b) / 2 : ℝ) : ℂ) * z + (((a - b) / 2 : ℝ) : ℂ) * star z).im = b * z.im := by
  constructor <;> simp [Complex.mul_re, Complex.mul_im] <;> ring

end Mollu.FeaturePanels
