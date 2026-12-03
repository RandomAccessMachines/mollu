import Lean.Elab.Tactic.Omega
import Mathlib.Algebra.Field.ZMod
import Mathlib.Algebra.Polynomial.Degree.Lemmas
import Mathlib.Algebra.Polynomial.Roots
import Mathlib.Order.Interval.Finset.Nat

namespace Mollu.RawSelectorDepth

/-- Arithmetic available from one raw scalar after specializing all fixed inputs. -/
inductive Circuit (R : Type*) where
  | input
  | constant (value : R)
  | add (left right : Circuit R)
  | scale (scalar : R) (operand : Circuit R)
  | mul (left right : Circuit R)

namespace Circuit

def depth {R : Type*} : Circuit R → ℕ
  | .input | .constant _ => 0
  | .add left right => max left.depth right.depth
  | .scale _ operand => operand.depth
  | .mul left right => max left.depth right.depth + 1

noncomputable def polynomial {R : Type*} [Semiring R] : Circuit R → Polynomial R
  | .input => Polynomial.X
  | .constant value => Polynomial.C value
  | .add left right => left.polynomial + right.polynomial
  | .scale scalar operand => Polynomial.C scalar * operand.polynomial
  | .mul left right => left.polynomial * right.polynomial

/-- Public linear work preserves the degree bound. A binary product can double it. -/
theorem natDegree_polynomial_le {R : Type*} [Semiring R] (c : Circuit R) :
    c.polynomial.natDegree ≤ 2 ^ c.depth := by
  induction c with
  | input => simpa [polynomial, depth] using (Polynomial.natDegree_X_le (R := R))
  | constant value => simp [polynomial, depth]
  | add left right ihLeft ihRight =>
      simp only [polynomial, depth]
      exact Polynomial.natDegree_add_le_of_degree_le
        (ihLeft.trans (Nat.pow_le_pow_right (by decide) (le_max_left _ _)))
        (ihRight.trans (Nat.pow_le_pow_right (by decide) (le_max_right _ _)))
  | scale scalar operand ih =>
      exact (Polynomial.natDegree_C_mul_le scalar operand.polynomial).trans ih
  | mul left right ihLeft ihRight =>
      let d := max left.depth right.depth
      have hLeft : left.polynomial.natDegree ≤ 2 ^ d :=
        ihLeft.trans (Nat.pow_le_pow_right (by decide) (le_max_left _ _))
      have hRight : right.polynomial.natDegree ≤ 2 ^ d :=
        ihRight.trans (Nat.pow_le_pow_right (by decide) (le_max_right _ _))
      change (left.polynomial * right.polynomial).natDegree ≤ 2 ^ (d + 1)
      rw [pow_succ, Nat.mul_two]
      exact Polynomial.natDegree_mul_le.trans (Nat.add_le_add hLeft hRight)

/-- More than 256 distinct forced roots and a nonzero witness rule out depth eight. -/
theorem depth_ge_nine_of_roots {F : Type*} [Field F] (c : Circuit F) (roots : Finset F)
    (card : 256 < roots.card) (vanishes : ∀ x ∈ roots, c.polynomial.eval x = 0)
    (witness : F) (nonzero : c.polynomial.eval witness ≠ 0) : 9 ≤ c.depth := by
  have hp : c.polynomial ≠ 0 := fun h => nonzero (by simp [h])
  have roots_le : roots.card ≤ c.polynomial.natDegree := by
    apply Polynomial.card_le_degree_of_subset_roots
    intro x hx
    exact (Polynomial.mem_roots hp).2 (vanishes x (Finset.mem_def.2 hx))
  by_contra hDepth
  have hEight : c.depth ≤ 8 := by omega
  have hPower : 2 ^ c.depth ≤ 2 ^ 8 := Nat.pow_le_pow_right (by decide) hEight
  have hCard : roots.card ≤ 256 := roots_le.trans (c.natDegree_polynomial_le.trans hPower)
  omega

/-- The row covering addresses 112 through 127 in the B144 interval contract. -/
theorem b144_high_selector_depth [Fact (Nat.Prime 95_813_633)]
    (c : Circuit (ZMod 95_813_633))
    (selector : ∀ a : ℕ, 111 ≤ a → a ≤ 402 →
      c.polynomial.eval (a : ZMod 95_813_633) = if 112 ≤ a ∧ a ≤ 127 then 1 else 0) :
    9 ≤ c.depth := by
  let offRow := Finset.Icc 111 402 \ Finset.Icc 112 127
  let castAddress (a : ℕ) : ZMod 95_813_633 := a
  have rowSubset : Finset.Icc 112 127 ⊆ Finset.Icc (111 : ℕ) 402 := by
    intro a ha
    have h := Finset.mem_Icc.mp ha
    exact Finset.mem_Icc.mpr ⟨by omega, by omega⟩
  have offCard : offRow.card = 276 := by
    simp [offRow, Finset.card_sdiff_of_subset rowSubset]
  have offBounds (a : ℕ) (ha : a ∈ offRow) : 111 ≤ a ∧ a ≤ 402 :=
    Finset.mem_Icc.mp (Finset.mem_sdiff.mp ha).1
  have castInjective : Set.InjOn castAddress ↑offRow := by
    intro a ha b hb heq
    have ha' := (offBounds a ha).2
    have hb' := (offBounds b hb).2
    have hmod := (ZMod.natCast_eq_natCast_iff' a b 95_813_633).mp heq
    rwa [Nat.mod_eq_of_lt (by omega : a < 95_813_633),
      Nat.mod_eq_of_lt (by omega : b < 95_813_633)] at hmod
  have rootCard : 256 < (offRow.image castAddress).card := by
    rw [Finset.card_image_iff.mpr castInjective, offCard]
    decide
  refine c.depth_ge_nine_of_roots (offRow.image castAddress) rootCard ?_ (castAddress 112) ?_
  · intro x hx
    obtain ⟨a, ha, rfl⟩ := Finset.mem_image.mp hx
    have h := offBounds a ha
    have away : ¬(112 ≤ a ∧ a ≤ 127) := fun haRow =>
      (Finset.mem_sdiff.mp ha).2 (Finset.mem_Icc.mpr haRow)
    simpa [castAddress, away] using selector a h.1 h.2
  · have at112 := selector 112 (by decide) (by decide)
    change c.polynomial.eval ((112 : ℕ) : ZMod 95_813_633) ≠ 0
    rw [at112, if_pos (by decide)]
    exact one_ne_zero

end Circuit

end Mollu.RawSelectorDepth
