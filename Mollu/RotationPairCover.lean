import Mathlib.Algebra.Field.ZMod
import Mathlib.Data.Finset.Sym
import Mathlib.Tactic.NormNum

namespace Mollu.RotationPairCover

open Sym2

/-- Two directly provisioned cyclic offsets compose by commutative addition. -/
def pairSum {G : Type*} [AddCommMonoid G] : Sym2 G → G :=
  Sym2.lift ⟨fun a b => a + b, add_comm⟩

/-- Reordering two offsets gives the same effective rotation. -/
theorem cover_card_bound {G : Type*} [DecidableEq G] [Fintype G] [AddCommMonoid G]
    (keys : Finset G) (covers : ∀ r : G, ∃ a ∈ keys, ∃ b ∈ keys, a + b = r) :
    Fintype.card G ≤ (keys.card + 1).choose 2 := by
  have contained : Finset.univ ⊆ keys.sym2.image pairSum := by
    intro r _
    obtain ⟨a, left, b, right, sum⟩ := covers r
    exact Finset.mem_image.mpr ⟨s(a, b), Finset.mk_mem_sym2_iff.mpr ⟨left, right⟩, sum⟩
  have card := (Finset.card_le_card contained).trans Finset.card_image_le
  simpa only [Finset.card_univ, Finset.card_sym2] using card

/-- A dense 4,096-slot transform with a two-shift cover needs 90 nonidentity offsets. -/
theorem native_4096_key_floor (keys : Finset (ZMod 4096)) (identity : 0 ∈ keys)
    (covers : ∀ r : ZMod 4096, ∃ a ∈ keys, ∃ b ∈ keys, a + b = r) :
    90 ≤ (keys.erase 0).card := by
  have cardinal : 4096 ≤ (keys.card + 1).choose 2 := by
    simpa only [ZMod.card] using cover_card_bound keys covers
  have size : 91 ≤ keys.card := by
    by_contra h
    have at_most : keys.card + 1 ≤ 91 := by omega
    have small_choose : Nat.choose 91 2 = 4095 := by decide
    have impossible := cardinal.trans (Nat.choose_le_choose 2 at_most)
    rw [small_choose] at impossible
    omega
  rw [Finset.card_erase_of_mem identity]
  omega

end Mollu.RotationPairCover
