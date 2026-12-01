import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.BigOperators.Group.Finset.Sigma
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Group.Subgroup.Defs
import Mathlib.Data.Finset.Prod
import Mathlib.Data.Finset.SDiff

namespace Mollu.Diagonal

variable {G R : Type*} [Fintype G] [AddCommGroup G] [Semiring R]

/-- The first index is the offset and the second is the output slot. -/
abbrev Table (G R : Type*) := G → G → R

def apply (a : Table G R) (x : G → R) (i : G) : R :=
  ∑ k : G, a k i * x (i + k)

def compose (a t : Table G R) (k i : G) : R :=
  ∑ u : G, a u i * t (k - u) (i + u)

theorem apply_compose (a t : Table G R) (x : G → R) (i : G) :
    apply (compose a t) x i = apply a (apply t x) i := by
  classical
  calc
    apply (compose a t) x i =
        ∑ k : G, ∑ u : G, (a u i * t (k - u) (i + u)) * x (i + k) := by
          simp only [apply, compose, Finset.sum_mul]
    _ = ∑ u : G, ∑ k : G, (a u i * t (k - u) (i + u)) * x (i + k) := Finset.sum_comm
    _ = ∑ u : G, ∑ v : G, (a u i * t v (i + u)) * x ((i + u) + v) := by
      refine Finset.sum_congr rfl ?_
      intro u _
      let shift : G ≃ G :=
        ⟨fun v => u + v, fun k => k - u,
          fun v => by
            change u + v - u = v
            rw [add_comm u v, add_sub_cancel_right],
          fun k => by
            change u + (k - u) = k
            rw [add_comm u (k - u), sub_add_cancel]⟩
      calc
        (∑ k : G, (a u i * t (k - u) (i + u)) * x (i + k)) =
            ∑ v : G, (a u i * t ((u + v) - u) (i + u)) * x (i + (u + v)) :=
          (Equiv.sum_comp shift _).symm
        _ = _ := by
          refine Finset.sum_congr rfl ?_
          intro v _
          rw [add_comm u v, add_sub_cancel_right, add_comm v u, add_assoc]
    _ = apply a (apply t x) i := by simp only [apply, Finset.mul_sum, mul_assoc]

variable [DecidableEq G]

/-- The giant group uses pre-shifted masks. The outer sum rotates each group result. -/
def grouped (a : Table G R) (x : G → R) (baby giant : G → G) (i : G) : R :=
  ∑ g : G, ∑ k ∈ Finset.univ.filter (fun k => giant k = g),
    a k (i + g - g) * x (i + g + baby k)

theorem apply_grouped (a : Table G R) (x : G → R) (baby giant : G → G)
    (split : ∀ k, giant k + baby k = k) (i : G) :
    grouped a x baby giant i = apply a x i := by
  unfold grouped apply
  simp only [add_sub_cancel_right, Finset.sum_filter]
  rw [Finset.sum_comm]
  refine Finset.sum_congr rfl ?_
  intro k _
  rw [Finset.sum_eq_single (giant k)]
  · simp only [add_assoc, split, if_true]
  · intro g _ hne
    exact if_neg hne.symm
  · simp

/-- Translating both offset sets in opposite directions preserves the grouped map. -/
theorem apply_rebased (a : Table G R) (x : G → R) (baby giant : G → G)
    (split : ∀ k, giant k + baby k = k) (δ i : G) :
    grouped a x (fun k => baby k + δ) (fun k => giant k - δ) i = apply a x i := by
  apply apply_grouped
  intro k
  calc
    (giant k - δ) + (baby k + δ) = giant k + baby k := by simp [sub_eq_add_neg, add_assoc, add_comm, add_left_comm]
    _ = k := split k

/-- Set of offsets whose public mask has a nonzero entry. -/
noncomputable def support (a : Table G R) : Finset G := by
  classical
  exact Finset.univ.filter fun k => ∃ i, a k i ≠ 0

omit [AddCommGroup G] [DecidableEq G] in
theorem mem_support (a : Table G R) (k : G) :
    k ∈ support a ↔ ∃ i, a k i ≠ 0 := by
  classical
  simp [support]

def sumset (s t : Finset G) : Finset G :=
  (s ×ˢ t).image fun pair => pair.1 + pair.2

theorem compose_support_subset (a t : Table G R) :
    support (compose a t) ⊆ sumset (support a) (support t) := by
  classical
  intro k hk
  obtain ⟨i, hi⟩ := (mem_support _ _).mp hk
  by_contra hout
  apply hi
  unfold compose
  apply Finset.sum_eq_zero
  intro u _
  by_cases ha : a u i = 0
  · simp [ha]
  by_cases ht : t (k - u) (i + u) = 0
  · simp [ht]
  exact False.elim (hout (Finset.mem_image.mpr
    ⟨(u, k - u), Finset.mem_product.mpr
      ⟨(mem_support _ _).mpr ⟨i, ha⟩, (mem_support _ _).mpr ⟨i + u, ht⟩⟩,
      (add_comm u (k - u)).trans (sub_add_cancel k u)⟩))

/-- A unique supported pair with a nonzero product witnesses each surviving offset. -/
theorem compose_support_eq_of_unique (a t : Table G R)
    (unique : ∀ u ∈ support a, ∀ v ∈ support t, ∀ u' ∈ support a, ∀ v' ∈ support t,
      u + v = u' + v' → u = u')
    (overlap : ∀ u ∈ support a, ∀ v ∈ support t, ∃ i, a u i * t v (i + u) ≠ 0) :
    support (compose a t) = sumset (support a) (support t) := by
  apply Finset.Subset.antisymm (compose_support_subset a t)
  intro k hk
  obtain ⟨⟨u, v⟩, hpair, rfl⟩ := Finset.mem_image.mp hk
  obtain ⟨hu, hv⟩ := Finset.mem_product.mp hpair
  obtain ⟨i, hnz⟩ := overlap u hu v hv
  apply (mem_support _ _).mpr
  refine ⟨i, ?_⟩
  unfold compose
  rw [Finset.sum_eq_single u]
  · rwa [add_comm u v, add_sub_cancel_right]
  · intro u' _ hne
    by_cases ha : a u' i = 0
    · simp [ha]
    by_cases ht : t (u + v - u') (i + u') = 0
    · simp [ht]
    have hu' := (mem_support a u').mpr ⟨i, ha⟩
    have hv' := (mem_support t (u + v - u')).mpr ⟨i + u', ht⟩
    have hs : u + v = u' + (u + v - u') := by
      rw [add_comm u' (u + v - u'), sub_add_cancel]
    exact False.elim (hne (unique u hu v hv u' hu' _ hv' hs).symm)
  · simp

theorem compose_supported_on_subgroup (a t : Table G R) (h : AddSubgroup G)
    (ha : ∀ k ∈ support a, k ∈ h) (ht : ∀ k ∈ support t, k ∈ h) :
    ∀ k ∈ support (compose a t), k ∈ h := by
  intro k hk
  obtain ⟨⟨u, v⟩, huv, rfl⟩ := Finset.mem_image.mp (compose_support_subset a t hk)
  exact h.add_mem (ha _ (Finset.mem_product.mp huv).1) (ht _ (Finset.mem_product.mp huv).2)

omit [Fintype G] in
theorem card_le_two_set_capacity (s baby giant : Finset G) (h : s ⊆ sumset baby giant) :
    s.card ≤ baby.card * giant.card := by
  calc
    s.card ≤ (sumset baby giant).card := Finset.card_le_card h
    _ ≤ baby.card * giant.card := by
      simpa [sumset, Finset.card_product] using
        (Finset.card_image_le (s := baby ×ˢ giant) (f := fun pair => pair.1 + pair.2))

omit [Fintype G] in
theorem card_le_rotation_capacity (s baby giant : Finset G) (h : s ⊆ sumset baby giant) :
    s.card ≤ ((baby.erase 0).card + 1) * ((giant.erase 0).card + 1) := by
  have card_bound (offsets : Finset G) : offsets.card ≤ (offsets.erase 0).card + 1 := by
    by_cases hzero : 0 ∈ offsets
    · rw [Finset.card_erase_add_one hzero]
    · simp [Finset.erase_eq_of_notMem hzero]
  exact (card_le_two_set_capacity s baby giant h).trans
    (Nat.mul_le_mul (card_bound baby) (card_bound giant))

omit [Fintype G] [AddCommGroup G] in
/-- Count fresh keys by subtracting cache hits and duplicate uncached offsets in the two roles. -/
theorem card_fresh_keys (baby giant known : Finset G) :
    ((baby ∪ giant) \ known).card + (baby ∩ known).card + (giant ∩ known).card
      + ((baby ∩ giant) \ known).card = baby.card + giant.card := by
  have hB := Finset.card_sdiff_add_card_inter baby known
  have hG := Finset.card_sdiff_add_card_inter giant known
  have hBG := Finset.card_union_add_card_inter (baby \ known) (giant \ known)
  have hu : (baby \ known) ∪ (giant \ known) = (baby ∪ giant) \ known := by
    ext key
    by_cases h : key ∈ known <;> simp [h]
  have hi : (baby \ known) ∩ (giant \ known) = (baby ∩ giant) \ known := by
    ext key
    by_cases h : key ∈ known <;> simp [h]
  rw [hu, hi] at hBG
  omega

end Mollu.Diagonal
