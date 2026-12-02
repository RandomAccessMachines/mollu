# Batch 022 frozen joint evaluation-key security boundary & lattice audit statement

Frozen on 2026-12-02 against Mollu `6770a8a` and Lattigo v6.2.0.

The graph theorems keep their original Lean interfaces. They characterize obstructions to a strict topological order and compose assumed per-step bounds. Constructing the transcript hybrids and establishing those bounds remain open. The concrete work screens selected profiles under an ordinary-LWE model. The corrected inventory and external estimates supersede the historical screening conclusions. [Exposure correction](../reviews/batch-022-exposure-correction.md)

## Formal security-graph model (`Mollu.KeyGraphSecurity`)

Model an evaluation-key transcript as a finite list of switching banks (`KeyEdge V`):
- Vertices `V` represent secret keys.
- Each bank `e : KeyEdge V` has source `src : V`, destination `dst : V`, modulus bit-length `modBits : ℕ`, and sample count `rows : ℕ`.
- A topological peeling order is a function `rank : V → ℕ` such that `∀ e ∈ edges, rank e.src < rank e.dst`.

## Frozen theorem targets (`Mollu.KeyGraphSecurity`)

1. `acyclic_hybrid_peeling` telescopes any sequence of `k` distinguishing probabilities with assumed step bounds `|prob j - prob (j + 1)| ≤ ε j` to obtain `|prob 0 - prob k| ≤ ∑ j : Fin k, ε j`. Instantiating the sequence with a topological peeling is a separate obligation.
2. `cycle_forbids_topological_order`: If a directed key graph admits a nonempty directed cycle (`DirPath edges v v` with positive length), then `¬ ∃ rank : V → ℕ, IsTopoOrder edges rank`.
3. `self_loop_forbids_topological_order` and `two_cycle_forbids_topological_order` show that relinearization or Galois self-loops (`s → s`) and sparse-secret encapsulation (`dense → sparse → dense`) forbid this strict topological strategy.
4. `postprocessing_advantage_le`: Any deterministic restriction/projection of a key transcript (such as Batch 017/018 consumer key-prefix capping) cannot increase the distinguishing advantage of any distinguisher class closed under precomposition (`|P(D (cap X)) - P(D (cap Y))| ≤ bound` whenever all distinguishers `D'` satisfy `|P(D' X) - P(D' Y)| ≤ bound`).
5. `multi_basis_transcript_dominates` bounds the total number of rows and the maximum modulus bit length when appending a bank. This counts rows and gives no claim about sample independence.
6. `mollu_refresh_graph_has_cycles` and `forward_only_graph_acyclic` give finite witnesses for the refresh bridge cycle and an acyclic forward-only bridge. The realized deployment inventory is recorded separately.

## Corrected lattice screening contract

- The local model compares primal uSVP, dual, and sparse-secret meet-in-the-middle cost estimates at checked feasible endpoints within its search budget.
- The uniform-ternary Category 128 modulus ceilings from Bossuat et al. Table 5.2 supply a comparison reference. The local offset is a heuristic. [Published Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)
- Profiles tied to actual parameter products are separated from hypothetical and development profiles. Later refresh deployments have per-secret, per-bank exposure inventories, including capped derivation and aggregate error laws.
- Pinned external estimates cover a bounded attack set on ordinary-LWE projections of the decision profiles. Ring-aware decoding, aggregate error modeling, and joint circular/KDM security remain open.
