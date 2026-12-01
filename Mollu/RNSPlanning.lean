import Mathlib.Data.Fintype.Basic
import Mathlib.Order.Basic

namespace Mollu.RNSPlanning

abbrev Cost (I : Type*) := I → ℕ

variable {I : Type*} [Fintype I]

local instance costDecidableLE : DecidableLE (Cost I) :=
  fun _ _ => Fintype.decidableForallFintype

/-- A representative frontier contains only realized costs and weakly dominates
    the cost of every candidate it represents. -/
def Covers (front choices : List (Cost I)) : Prop :=
  (∀ x ∈ front, x ∈ choices) ∧ ∀ x ∈ choices, ∃ y ∈ front, y ≤ x

def insert (front : List (Cost I)) (x : Cost I) : List (Cost I) :=
  if ∃ y ∈ front, y ≤ x then front
  else x :: front.filter (fun y => decide (¬x ≤ y))

def prune : List (Cost I) → List (Cost I)
  | [] => []
  | x :: rest => insert (prune rest) x

private theorem insert_covers (front : List (Cost I)) (x : Cost I) :
    Covers (insert front x) (x :: front) := by
  unfold insert
  split
  · rename_i previous
    constructor
    · exact fun z hz => List.mem_cons_of_mem x hz
    · intro z hz
      rcases List.mem_cons.mp hz with rfl | old
      · exact previous
      · exact ⟨z, old, le_rfl⟩
  · constructor
    · intro z hz
      rcases List.mem_cons.mp hz with rfl | kept
      · exact List.mem_cons_self
      · exact List.mem_cons_of_mem x (List.mem_filter.mp kept).1
    · intro z hz
      rcases List.mem_cons.mp hz with rfl | old
      · exact ⟨_, List.mem_cons_self, le_rfl⟩
      · by_cases drops : x ≤ z
        · exact ⟨x, List.mem_cons_self, drops⟩
        · exact ⟨z, List.mem_cons_of_mem x (List.mem_filter.mpr ⟨old, by simpa using drops⟩), le_rfl⟩

omit [Fintype I] in
private theorem Covers.trans {front middle all : List (Cost I)}
    (h₁ : Covers front middle) (h₂ : Covers middle all) : Covers front all := by
  refine ⟨fun x hx => h₂.1 x (h₁.1 x hx), ?_⟩
  intro x hx
  obtain ⟨y, hy, hyx⟩ := h₂.2 x hx
  obtain ⟨z, hz, hzy⟩ := h₁.2 y hy
  exact ⟨z, hz, le_trans hzy hyx⟩

omit [Fintype I] in
private theorem covers_cons {front choices : List (Cost I)}
    (h : Covers front choices) (x : Cost I) : Covers (x :: front) (x :: choices) := by
  constructor
  · intro y hy
    rcases List.mem_cons.mp hy with rfl | hy
    · exact List.mem_cons_self
    · exact List.mem_cons_of_mem x (h.1 y hy)
  · intro y hy
    rcases List.mem_cons.mp hy with rfl | hy
    · exact ⟨_, List.mem_cons_self, le_rfl⟩
    · obtain ⟨z, hz, hzy⟩ := h.2 y hy
      exact ⟨z, List.mem_cons_of_mem x hz, hzy⟩

theorem prune_covers (choices : List (Cost I)) : Covers (prune choices) choices := by
  induction choices with
  | nil => simp [prune, Covers]
  | cons x rest previous =>
    exact (insert_covers (prune rest) x).trans (covers_cons previous x)

theorem prune_antichain (choices : List (Cost I)) :
    (prune choices).Pairwise (fun x y => (¬x ≤ y) ∧ (¬y ≤ x)) := by
  induction choices with
  | nil => simp [prune]
  | cons x rest previous =>
    simp only [prune, insert]
    split
    · exact previous
    · rename_i absent
      rw [List.pairwise_cons]
      refine ⟨?_, previous.filter _⟩
      intro y hy
      obtain ⟨old, kept⟩ := List.mem_filter.mp hy
      exact ⟨by simpa using kept, fun better => absent ⟨y, old, better⟩⟩

def extend (front : List (Cost I)) (edge : Cost I) : List (Cost I) :=
  front.map (fun x i => x i + edge i)

structure Incoming (I : Type*) where
  retained : List (Cost I)
  exactChoices : List (Cost I)
  edge : Cost I

/-- One layer of the partition DAG. Each incoming edge has the same completion
    opportunities for every state reaching its target endpoint. -/
theorem step_covers (incoming : List (Incoming I))
    (previous : ∀ entry ∈ incoming, Covers entry.retained entry.exactChoices) :
    Covers (prune (incoming.flatMap fun entry => extend entry.retained entry.edge))
      (incoming.flatMap fun entry => extend entry.exactChoices entry.edge) := by
  apply (prune_covers _).trans
  constructor
  · intro cost hcost
    obtain ⟨entry, mem, hentry⟩ := List.mem_flatMap.mp hcost
    obtain ⟨x, hx, rfl⟩ := List.mem_map.mp hentry
    exact List.mem_flatMap.mpr ⟨entry, mem, List.mem_map.mpr ⟨x, (previous entry mem).1 x hx, rfl⟩⟩
  · intro cost hcost
    obtain ⟨entry, mem, hentry⟩ := List.mem_flatMap.mp hcost
    obtain ⟨x, hx, rfl⟩ := List.mem_map.mp hentry
    obtain ⟨y, hy, dominates⟩ := (previous entry mem).2 x hx
    refine ⟨fun i => y i + entry.edge i, ?_, ?_⟩
    · exact List.mem_flatMap.mpr ⟨entry, mem, List.mem_map.mpr ⟨y, hy, rfl⟩⟩
    · intro i
      exact Nat.add_le_add_right (dominates i) _

omit [Fintype I] in
theorem minimal_cost_retained {front choices : List (Cost I)} (h : Covers front choices)
    {x : Cost I} (realized : x ∈ choices)
    (minimal : ∀ y ∈ choices, y ≤ x → x ≤ y) : x ∈ front := by
  obtain ⟨y, kept, dominates⟩ := h.2 x realized
  have eq : y = x := le_antisymm dominates (minimal y (h.1 y kept) dominates)
  simpa [eq] using kept

end Mollu.RNSPlanning
