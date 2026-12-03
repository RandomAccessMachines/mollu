import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Data.Finset.Card
import Mathlib.Data.Fintype.BigOperators

namespace Mollu.FoldSupport

open scoped BigOperators

variable {G : Type*} [DecidableEq G] [AddCommMonoid G] {k : ℕ}

/-- Offsets obtained by taking or skipping each available rotation gate. -/
def support (shift : Fin k → G) : List (Fin k) → Finset G
  | [] => {0}
  | key :: rest => support shift rest ∪ (support shift rest).image (fun x => shift key + x)

private theorem exists_counts (shift : Fin k → G) (gates : List (Fin k))
    (x : G) (hx : x ∈ support shift gates) :
    ∃ take : Fin k → ℕ, (∀ j, take j ≤ gates.count j) ∧ (∑ j, take j • shift j) = x := by
  induction gates generalizing x with
  | nil =>
      have zero : x = 0 := by simpa [support] using hx
      exact ⟨fun _ => 0, by simp, by simp [zero]⟩
  | cons key rest ih =>
      have count_cons (j : Fin k) :
          (key :: rest).count j = rest.count j + (if j = key then 1 else 0) := by
        by_cases equal : j = key
        · subst j
          simp
        · simp [equal, Ne.symm equal]
      change x ∈ support shift rest ∪ (support shift rest).image (fun y => shift key + y) at hx
      rcases Finset.mem_union.mp hx with hx | hx
      · obtain ⟨take, bounded, total⟩ := ih x hx
        refine ⟨take, fun j => ?_, total⟩
        rw [count_cons]
        exact (bounded j).trans (Nat.le_add_right _ _)
      · obtain ⟨y, hy, rfl⟩ := Finset.mem_image.mp hx
        obtain ⟨take, bounded, total⟩ := ih y hy
        refine ⟨fun j => take j + if j = key then 1 else 0, ?_, ?_⟩
        · intro j
          rw [count_cons]
          exact Nat.add_le_add_right (bounded j) _
        · have added : (∑ j : Fin k, (if j = key then 1 else 0 : ℕ) • shift j) = shift key := by
            rw [Finset.sum_eq_single key]
            · simp [one_nsmul]
            · intro j _ different
              simp [different]
            · simp
          simp only [add_nsmul, Finset.sum_add_distrib, total, added, add_comm]

/-- Every reachable shift is the image of a bounded vector of key-use counts. -/
theorem support_card_le (shift : Fin k → G) (gates : List (Fin k)) :
    (support shift gates).card ≤ ∏ j : Fin k, (gates.count j + 1) := by
  let choices : Finset ((j : Fin k) → Fin (gates.count j + 1)) := Finset.univ
  let evaluate (take : (j : Fin k) → Fin (gates.count j + 1)) : G := ∑ j, (take j).val • shift j
  have covered : support shift gates ⊆ choices.image evaluate := by
    intro x hx
    obtain ⟨take, bounded, total⟩ := exists_counts shift gates x hx
    exact Finset.mem_image.mpr ⟨fun j => ⟨take j, Nat.lt_succ_of_le (bounded j)⟩,
      Finset.mem_univ _, total⟩
  calc
    (support shift gates).card ≤ (choices.image evaluate).card := Finset.card_le_card covered
    _ ≤ choices.card := Finset.card_image_le
    _ = _ := by simp [choices]

end Mollu.FoldSupport
