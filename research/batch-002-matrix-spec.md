# Batch 002 matrix and cache targets

Frozen on 2026-12-02 before implementing the reference and encrypted fixtures.

## Workload contract

Use one head and real, dyadic inputs. For query rows $Q$, cache banks $K,V$, and a public capacity $c$, the operations yield the dense raw scores $S=QK^T$ and the linear contraction $Y=SV$. The inactive cache rows initially contain zero. The append takes an encrypted row with known zero padding and a public unused position $j$; it adds that row to the corresponding positions of $K,V$. This contract includes two successive appends at distinct public positions. The timed variants specify whether the evaluator must first shift an encrypted row from position zero. This work models the two encrypted attention contractions. Causal filtering, normalization, softmax, and autoregressive token selection belong to other circuits.

The local encrypted comparison uses the same RNS parameters and fixed-scale inputs within each profile. Each score slot represents a specified value. The final value output zeros slots outside its release layout using a public mask, with its level and rotation keys tracked. Physical ciphertext storage, required key material, allocations, and CPU time use separate units. Repetition counts and setup exclusions are fixed in the reproduction command.

## Exact targets

For any positive axis length $d$ and a unit $u$ in a commutative coefficient ring, constant projection in $R[Z]/(Z^d-u)$ of $\bigl(\sum_{k=0}^{d-1}a_kZ^k\bigr)\bigl(\sum_{k=0}^{d-1}b_kZ^{-k}\bigr)$ yields $\sum_k a_kb_k$. The existing Lean theorem covers the coefficient contraction after reciprocal reindexing. Use a quotient-arithmetic implementation with explicit inverse wraps as an independent finite model, and compare $QK^T$ and $SV$ on rectangular shapes. Replacing reciprocal exponents by ordinary exponents, or mismatching inverse-unit factors, should produce nonzero counterexamples.

For a unital coefficient ring let $L=[I,S_L]$ and $R=[I;S_R]$ act on two-by-two blocks, with $\phi(C)=LCR$. The proposed fixed-bridge bilinear product $C\diamond D=CBD$ satisfies $\phi(C\diamond D)=\phi(C)\phi(D)$ for all block matrices exactly when $B=RL$. Test all elementary block selectors in a finite model. This statement concerns the full block domain and a fixed public bridge. A randomized and restricted ciphertext domain, a different product, or a procedure with additional encrypted state has a different correctness and security claim.

The matrix summary update $M_{j+1}=M_j+k_j^T v_j$ for $M_j=K_j^TV_j$ preserves $Q M_{j+1}=QK_{j+1}^TV_{j+1}$ by associativity and the rank-one update. Test that equality and find two caches with the same summary and different scores. The summary has a smaller output contract and serves as a candidate for linear-state attention.
