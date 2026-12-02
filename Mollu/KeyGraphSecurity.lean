import Mathlib.Data.Real.Basic
import Mathlib.Algebra.BigOperators.Fin
import Mathlib.Data.List.Basic
import Mathlib.Tactic.Linarith

namespace Mollu.KeyGraphSecurity

open scoped BigOperators

/-- A published evaluation-key bank switching from `src` to `dst` at modulus `modBits`
    with `rows` RLWE samples. -/
structure KeyEdge (V : Type*) where
  src : V
  dst : V
  modBits : ℕ
  rows : ℕ
  deriving DecidableEq, Repr

/-- A strict topological peeling order assigns every source a strictly smaller rank than its target. -/
def IsTopoOrder {V : Type*} (edges : List (KeyEdge V)) (rank : V → ℕ) : Prop :=
  ∀ e ∈ edges, rank e.src < rank e.dst

/-- Nonempty directed path in the key-switching graph. -/
inductive DirPath {V : Type*} (edges : List (KeyEdge V)) : V → V → Prop
  | single {e : KeyEdge V} : e ∈ edges → DirPath edges e.src e.dst
  | step {e : KeyEdge V} {w : V} : e ∈ edges → DirPath edges e.dst w → DirPath edges e.src w

theorem dirPath_rank_lt {V : Type*} {edges : List (KeyEdge V)} {rank : V → ℕ}
    (htopo : IsTopoOrder edges rank) {u v : V} (p : DirPath edges u v) :
    rank u < rank v := by
  induction p with
  | single he => exact htopo _ he
  | step he _ ih => exact lt_trans (htopo _ he) ih

/-- Any directed cycle in the key-switching graph forbids a topological peeling order. -/
theorem cycle_forbids_topological_order {V : Type*} (edges : List (KeyEdge V))
    (v : V) (hcycle : DirPath edges v v) :
    ¬ ∃ rank : V → ℕ, IsTopoOrder edges rank := by
  rintro ⟨rank, htopo⟩
  exact Nat.lt_irrefl (rank v) (dirPath_rank_lt htopo hcycle)

/-- Any self-loop (relinearization `s → s` or Galois key `σ(s) → s`) forbids acyclic peeling. -/
theorem self_loop_forbids_topological_order {V : Type*} (edges : List (KeyEdge V))
    (e : KeyEdge V) (he : e ∈ edges) (hloop : e.src = e.dst) :
    ¬ ∃ rank : V → ℕ, IsTopoOrder edges rank := by
  apply cycle_forbids_topological_order edges e.src
  have hp : DirPath edges e.src e.dst := DirPath.single he
  rwa [← hloop] at hp

/-- Any directed 2-cycle (such as sparse-secret encapsulation `dense → sparse → dense`)
    forbids acyclic forward-only peeling. -/
theorem two_cycle_forbids_topological_order {V : Type*} (edges : List (KeyEdge V))
    (e₁ e₂ : KeyEdge V) (h₁ : e₁ ∈ edges) (h₂ : e₂ ∈ edges)
    (h12 : e₁.dst = e₂.src) (h21 : e₂.dst = e₁.src) :
    ¬ ∃ rank : V → ℕ, IsTopoOrder edges rank := by
  apply cycle_forbids_topological_order edges e₁.src
  have p₂ : DirPath edges e₂.src e₂.dst := DirPath.single h₂
  rw [h21] at p₂
  rw [← h12] at p₂
  exact DirPath.step h₁ p₂

/-- Telescoping hybrid advantage inequality over `k` sequential steps with assumed
    per-step bounds. Applying it to a key transcript requires separate hybrid games
    and a justification of those bounds. -/
theorem acyclic_hybrid_peeling (k : ℕ) (prob : ℕ → ℝ) (ε : Fin k → ℝ)
    (hstep : ∀ j : Fin k, |prob j.val - prob (j.val + 1)| ≤ ε j) :
    |prob 0 - prob k| ≤ ∑ j : Fin k, ε j := by
  induction k with
  | zero => simp
  | succ k ih =>
    have hprev := ih (fun j => ε j.castSucc) (fun j => hstep j.castSucc)
    have hlast := hstep ⟨k, Nat.lt_succ_self k⟩
    have hsplit : prob 0 - prob (k + 1) = (prob 0 - prob k) + (prob k - prob (k + 1)) := by linarith
    rw [hsplit, Fin.sum_univ_castSucc]
    exact (abs_add_le _ _).trans (add_le_add hprev hlast)

/-- Deterministic postprocessing (such as consumer key-prefix capping) cannot increase
    distinguishing advantage for any adversary class `Admissible` (e.g. PPT distinguishers)
    closed under precomposition with `cap`. -/
theorem postprocessing_advantage_le {T₁ T₂ : Type*}
    (cap : T₁ → T₂)
    (Admissible : (T₁ → Bool) → Prop)
    (probReal probIdeal : (T₁ → Bool) → ℝ)
    (bound : ℝ)
    (hfull : ∀ D : T₁ → Bool, Admissible D → |probReal D - probIdeal D| ≤ bound)
    (D₂ : T₂ → Bool)
    (hclosed : Admissible (fun x => D₂ (cap x))) :
    |probReal (fun x => D₂ (cap x)) - probIdeal (fun x => D₂ (cap x))| ≤ bound :=
  hfull (fun x => D₂ (cap x)) hclosed

/-- Total published RLWE rows across a key-switching bank list. -/
def totalRows {V : Type*} (edges : List (KeyEdge V)) : ℕ :=
  (edges.map KeyEdge.rows).sum

/-- Maximum active modulus bit-length across a key-switching bank list. -/
def maxModBits {V : Type*} : List (KeyEdge V) → ℕ
  | [] => 0
  | e :: rest => max e.modBits (maxModBits rest)

theorem totalRows_append {V : Type*} (e₁ e₂ : List (KeyEdge V)) :
    totalRows (e₁ ++ e₂) = totalRows e₁ + totalRows e₂ := by
  simp [totalRows, List.map_append, List.sum_append]

theorem maxModBits_append {V : Type*} (e₁ e₂ : List (KeyEdge V)) :
    maxModBits (e₁ ++ e₂) = max (maxModBits e₁) (maxModBits e₂) := by
  induction e₁ with
  | nil => simp [maxModBits]
  | cons e rest ih => simp [maxModBits, ih, Nat.max_assoc]

/-- Publishing additional auxiliary-basis banks increases total rows and weakly increases
    the maximum active modulus bit-length. -/
theorem multi_basis_transcript_dominates {V : Type*} (base extra : List (KeyEdge V)) :
    totalRows base ≤ totalRows (base ++ extra) ∧
      maxModBits base ≤ maxModBits (base ++ extra) := by
  rw [totalRows_append, maxModBits_append]
  exact ⟨Nat.le_add_right _ _, Nat.le_max_left _ _⟩

section ConcreteWitnesses

/-- Secret-key domains in Mollu's Batches 011–018 refresh pipeline. -/
inductive RefreshKey
  | dense
  | sparse
  deriving DecidableEq, Repr

/-- Representative native one-56 refresh graph with Galois/relin self-loops
    and the dense↔sparse bridge. The cycle witness uses only the endpoints.
    Deployment receipts give the realized row inventory. -/
def molluRefreshGraph : List (KeyEdge RefreshKey) :=
  [ ⟨.dense, .dense, 838, 323⟩,   -- Galois & relin keys under dense secret (native one-56)
    ⟨.dense, .sparse, 96, 1⟩,     -- Dense-to-sparse encapsulation at Q0*P0 (40 + 56 = 96 bits)
    ⟨.sparse, .dense, 838, 17⟩ ]  -- Sparse-to-dense return at full QP (838 bits)

theorem mollu_refresh_graph_has_cycles :
    ¬ ∃ rank : RefreshKey → ℕ, IsTopoOrder molluRefreshGraph rank := by
  apply two_cycle_forbids_topological_order molluRefreshGraph
    ⟨.dense, .sparse, 96, 1⟩ ⟨.sparse, .dense, 838, 17⟩
  · simp [molluRefreshGraph]
  · simp [molluRefreshGraph]
  · rfl
  · rfl

/-- Forward-only single-hop bridge (`dense → sparse`, no return edge, no self-loops). -/
def forwardOnlyGraph : List (KeyEdge RefreshKey) :=
  [ ⟨.dense, .sparse, 96, 1⟩ ]

theorem forward_only_graph_acyclic :
    ∃ rank : RefreshKey → ℕ, IsTopoOrder forwardOnlyGraph rank := by
  refine ⟨fun k => match k with | .dense => 0 | .sparse => 1, ?_⟩
  intro e he
  simp [forwardOnlyGraph] at he
  subst he
  decide

end ConcreteWitnesses

end Mollu.KeyGraphSecurity
