# Batch 292 · Complete lift obstruction for a repeated divisor

Frozen on 2026-12-04 KST before the Lean proof and tracked
oracle, from B291 integration b99a310. The exploratory scope
was frozen in the ignored preflight specification with
SHA-256 d86b1a092ad8ec663167221e0955ea6eba00573a04b7250b23b3efe7cc90e2fe.

Let d, M be integers with 2 ≤ d ≤ M. Define
r(x) = (x + (d·d)/2)/(d·d) with Euclidean integer division.
For each residue c modulo d·M, consider the complete set
of d lifts x_j = c + j·d·M for 0 ≤ j < d. Prove in Lean
that 0 < r(x_j)−r(x_i) < M whenever 0 ≤ i < j < d.
Prove that j ↦ r(x_j) mod M is injective on the same
interval, for arbitrary integer c. For x in [0,d²·M),
prove the exact decomposition into c=x mod dM and
j=x/(dM) with the stated ranges.

The executable oracle checks the frozen small roster
2 ≤ d ≤ 13, d ≤ M ≤ 27, and every original residue. It
also checks the exact B291 d=q13=86867969, M=product(q0..q12)
against the algebraic prerequisites. It does not enumerate
the B291 lift class. Preserve the one-dimensional
componentwise witness with d=17, M=97 and affine secret
one. The equal modular physical phases of (824,824) and
(−1,0) yield different outputs when each component is
rounded by d² and the rounded phases are reduced modulo M.

In the complete deterministic phase-only model, a sidecar
label must distinguish these d distinct answers for each
fixed c. The lift index is sufficient. This is not a
result about approximate outputs, restricted phases with
known centered lifts, or using ciphertext components to
implement a transform. Relate the repeated divisor to
omitting the first q13 rescale before the next stock square
as a scale condition. The ordinary two-rescale path and
a fused exact divide may also have different rounding
semantics. No new encryption, security or performance
claim.
