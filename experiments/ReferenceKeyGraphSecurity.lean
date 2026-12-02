import Mollu.KeyGraphSecurity

namespace Experiments.ReferenceKeyGraphSecurity

open Mollu.KeyGraphSecurity

theorem witness_mollu_refresh_cyclic :
    ¬ ∃ rank : RefreshKey → ℕ, IsTopoOrder molluRefreshGraph rank :=
  mollu_refresh_graph_has_cycles

theorem witness_forward_only_acyclic :
    ∃ rank : RefreshKey → ℕ, IsTopoOrder forwardOnlyGraph rank :=
  forward_only_graph_acyclic

theorem witness_multi_basis_dominance :
    let extra : List (KeyEdge RefreshKey) := [⟨.dense, .dense, 910, 84⟩]
    totalRows molluRefreshGraph ≤ totalRows (molluRefreshGraph ++ extra) ∧
      maxModBits molluRefreshGraph ≤ maxModBits (molluRefreshGraph ++ extra) :=
  multi_basis_transcript_dominates molluRefreshGraph [⟨.dense, .dense, 910, 84⟩]

end Experiments.ReferenceKeyGraphSecurity
