# Batch 022 frozen joint evaluation-key security boundary & lattice audit statement

Frozen on 2026-12-02 against Mollu `6770a8a` and Lattigo v6.2.0.
This batch closes the structural and concrete security gap (`SEC-01`, `SEC-05`–`SEC-07` in `research/assumptions.json`) by:
1. Formally proving in Lean (`Mollu/KeyGraphSecurity.lean`) the exact boundary between acyclic forward-only evaluation-key transcripts (reducible to standard RLWE + IND-CPA) and cyclic/self-referential transcripts (requiring KDM/circular security); and
2. Running a concrete, calibrated lattice-security audit of every realized Mollu `Q/P` parameter profile from Batches 001–018 against Bossuat et al. (FHE Security Guidelines, ePrint 2024/463) and Hou–Jiang (Ring-Aware Hybrid Decoding, ePrint 2026/366).

## Formal security-graph model (`Mollu.KeyGraphSecurity`)

Model an evaluation-key transcript as a finite list of switching banks (`KeyEdge V`):
- Vertices `V` represent secret keys.
- Each bank `e : KeyEdge V` has source `src : V`, destination `dst : V`, modulus bit-length `modBits : ℕ`, and sample count `rows : ℕ`.
- A topological peeling order is a function `rank : V → ℕ` such that `∀ e ∈ edges, rank e.src < rank e.dst`.

## Frozen theorem targets (`Mollu.KeyGraphSecurity`)

1. `acyclic_hybrid_peeling`: Given any real-to-ideal sequence of hybrid distinguishing probabilities `prob : ℕ → ℝ` over a topological peeling of depth `k` where each step `j < k` changes distinguishing probability by at most `ε j` (`|prob j - prob (j + 1)| ≤ ε j`), prove `|prob 0 - prob k| ≤ ∑ j : Fin k, ε j`.
2. `cycle_forbids_topological_order`: If a directed key graph admits a nonempty directed cycle (`DirPath edges v v` with positive length), then `¬ ∃ rank : V → ℕ, IsTopoOrder edges rank`.
3. `self_loop_forbids_topological_order` and `two_cycle_forbids_topological_order`: Corollaries proving that (a) any relinearization or Galois key (`s → s`) and (b) sparse-secret encapsulation (`dense → sparse → dense`) forbid forward-only peeling, isolating the exact KDM boundary.
4. `postprocessing_advantage_le`: Any deterministic restriction/projection of a key transcript (such as Batch 017/018 consumer key-prefix capping) cannot increase the distinguishing advantage of any distinguisher class closed under precomposition (`|P(D (cap X)) - P(D (cap Y))| ≤ bound` whenever all distinguishers `D'` satisfy `|P(D' X) - P(D' Y)| ≤ bound`).
5. `multi_basis_transcript_dominates`: Appending banks under an additional auxiliary basis `P'` increases total published sample rows (`totalRows (E ++ E') = totalRows E + totalRows E'`) and weakly increases the maximum active modulus bit-length (`maxModBits E ≤ maxModBits (E ++ E')`).
6. `mollu_refresh_graph_has_cycles` and `forward_only_graph_acyclic`: Explicit finite witnesses contrasting Mollu's Batches 011–018 refresh key graph (dense + sparse keys, Galois/relin self-loops, dense↔sparse bridge) against a forward-only acyclic bridge (`src → dst`).

## Concrete lattice audit contract (`experiments/lattice_security_audit.py`)

- Implement a transparent, auditable Python estimator for primal uSVP (core-SVP under classical BDGL16 `0.292 β`, MATZOV-adjusted classical, and quantum `0.265 β`), dual attack, and sparse-secret hybrid/meet-in-the-middle decoding (for fixed Hamming weight `H`).
- **Calibration check**: Reproduce the published Bossuat et al. (2024/463) Table 5.2 reference (`N = 32768`, uniform ternary secret, `σ = 3.19`, `log2(Q) = 868` → ~128-bit classical core-SVP) within stated tolerance, and document differences vs. full Sage `lattice-estimator`.
- **Profile audit**: Audit every realized Mollu profile from Batches 001–018 (toy N=256/4096, Batch 002 894-bit QP dense & `H=192`, Batch 004/007/010 one-56 / two-42 / two-35, Batch 011–018 full-ring `N=32768` native/grouped/mixed, and the sparse encapsulation secret `H=32` at both `Q_0 P_0` and full `QP`).
- **Falsification / disclosure gate**: Explicitly flag every profile falling below 128-bit classical security.
