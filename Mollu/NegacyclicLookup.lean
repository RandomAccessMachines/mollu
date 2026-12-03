import Mollu.TorusResidue
import Mathlib.Data.ZMod.Basic
import Mathlib.Tactic.NormNum

namespace Mollu.NegacyclicLookup

/-- Read a half-table at a canonical address in `[0, 2 * degree)`. -/
def signedRead {A : Type*} [Neg A] (degree : ℤ) (half : ℤ → A) (k : ℤ) : A :=
  if k < degree then half k else -half (k - degree)

theorem signed_read_add_half {A : Type*} [Neg A] (degree : ℤ) (half : ℤ → A)
    (k : ℤ) (nonnegative : 0 ≤ k) (inside : k < degree) :
    signedRead degree half (k + degree) = -(signedRead degree half k) := by
  have upper : ¬ k + degree < degree := by omega
  simp [signedRead, inside, upper]

/-- Exact ideal-word address for the B178 degree-512, dilation-768 chart. -/
def b178Address (word : ℤ) : ℤ :=
  Mollu.TorusResidue.nearestWord (1024 * 768 * word) (2 ^ 46) % 1024

/-- The two head-2 words cannot both decode to the literal negative sign. -/
theorem b178_literal_sign_obstruction (half : ℤ → ZMod 17) :
    ¬ (signedRead 512 half (b178Address 153792282498) = -1 ∧
       signedRead 512 half (b178Address 199638619910) = -1) := by
  have first : b178Address 153792282498 = 183 + 512 := by
    norm_num [b178Address, Mollu.TorusResidue.nearestWord]
  have second : b178Address 199638619910 = 183 := by
    norm_num [b178Address, Mollu.TorusResidue.nearestWord]
  rintro ⟨negativeFirst, negativeSecond⟩
  rw [first] at negativeFirst
  rw [second] at negativeSecond
  rw [signed_read_add_half 512 half 183 (by decide) (by decide), negativeSecond,
    neg_neg] at negativeFirst
  exact (by decide : (1 : ZMod 17) ≠ -1) negativeFirst

end Mollu.NegacyclicLookup
