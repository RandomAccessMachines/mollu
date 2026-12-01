# Cyclic support at the refresh boundary

## Abstract

Composition of two public diagonal maps preserves slot semantics. Aligned offsets can preserve sparsity and remove one rescale. A transversal composition can create a dense operator that needs more rotations, masks, and keys. We prove support conditions in Lean and measure both directions on a reduced CKKS refresh.

## Problem and related work

For one standard-ring CKKS ciphertext, let the last linear factor $T$ of SlotsToCoeffs follow a common nonlinear refresh prefix. The workload immediately applies a public projection $A$. The task is to return the same approximate slot vector with a restored computational budget.

Public transform fusion and matching-granularity savings appear directly in NeuJeans §4.2, including examples where additional fusion densifies the map. Fast and Fused combines plaintext–ciphertext matrix multiplication with bootstrapping under a different packing mechanism. Lodia tracks diagonal growth when merging adjacent factors. The comparison here uses native Lattigo double-hoisted BSGS and studies the cyclic support conditions and opposing workloads. [NeuJeans](https://arxiv.org/html/2312.04356#S4.SS2), [Fast and Fused](https://eprint.iacr.org/2024/1284), [Lodia](https://eprint.iacr.org/2025/1425), [Halevi–Shoup](https://eprint.iacr.org/2018/244), [Bossuat et al.](https://eprint.iacr.org/2020/1203)

## Construction and theorem

In $G=\mathbb Z/n$, public masks are indexed by offset $k$ and output slot $i$. A rotation sends $x_i$ to $x_{i+k}$.

$$
D_T(x)_i=\sum_k T_k(i)x_{i+k},\qquad
C_k(i)=\sum_u A_u(i)T_{k-u}(i+u).
$$

Expanding both evaluations and reindexing the inner sum by $k=u+v$ proves $D_C=D_A\circ D_T$. The proof holds over any semiring and preserves the multiplication order. Over a finite offset group, the support of $C$ lies in $\operatorname{supp}(A)+\operatorname{supp}(T)$. A shared subgroup bounds that sumset. Conversely, if each pair has a unique sum and a nonzero coefficient product somewhere, every offset in the sumset survives. The BSGS proof uses the assignment $k=b(k)+g(k)$ and masks evaluated at $i-g(k)$ before the giant rotation. [Lean definitions and proofs](../Mollu/Diagonal.lean)

A real-slot model permits perturbation on the incoming refresh output and another from the fused implementation. For each row $i$, the resulting absolute error is at most

$$
\left(\sum_k |C_k(i)|\right)\epsilon+\eta,
$$

when the prefix error is at most $\epsilon$ and the local fused error at most $\eta$. With a common incoming prefix, sequential evaluation carries the same incoming error through $AT$ plus errors from $T$ and $A$. An intermediate $T$ error bound $\eta_T$ contributes at most the relevant row gain of $A$ times $\eta_T$. A local $A$ error contributes separately. Decode error, mask encoding, key switching, rescale, rounding, and EvalMod approximation all need their own bounds in complex CKKS. [Lean real error proof](../Mollu/Error.lean)

## Complexity and memory

For $m$ active diagonals with baby set $B$ and giant set $H$, one layer of this model has $m$ public mask products. Its active rotations are $|B\setminus\{0\}|+|H\setminus\{0\}|$. Distinct key use is the union of the two offset sets across stages and includes the shared refresh prefix. The proven bound is $m\le |B||H|\le(r_b+1)(r_g+1)$. Hoisting can share decomposition within one input. The two dependent stage inputs in this comparison use separate decompositions.

Public precomputation takes $O(n|S_A||S_T|)$ coefficient operations and can be amortized across inputs with the same public projection. For a one-factor fusion with the same mask scale, one rescale disappears. Encoded mask size also depends on ring dimension, the level at which masks are encoded and auxiliary modulus. A final level drop makes the timing outputs comparable. Retaining that prime gives a separate budget result.

The aligned family has $S_A\subseteq S_T=H$ for a small subgroup $H$ and typically keeps at most $|H|$ masks. If $S_A=S_T=H$ and no offsets cancel, two equally scheduled factors can become one factor with half as many rotations and mask products and the same distinct rotation keys.

The expansion family takes $n=m^2$, $m=t^2$, $S_A=\{0,\ldots,m-1\}$, and $S_T=\{0,m,\ldots,(m-1)m\}$. Positive constant masks over $\mathbb Z$ give full fused support $m^2$. Canonical BSGS widths $t$ and $mt$ give at most $4t-4$ rotations in total across the two factors. The capacity theorem requires at least $2m-2$ rotations for any one-layer two-set BSGS decomposition, achieved by width $m$ in this family. Masks go from $2m$ to $m^2$. The result concerns schedules in the stated family. Factorized execution remains available.

## Security and applicability

The experiment pairs the same ciphertext, fixed evaluation-key superset and cryptographic profile. A future IND-CPA claim would require a challenge over the stated message space, with the adversary given the published evaluation keys and the challenge encryption. Given a security game already proved for that exact key exposure, deterministic public evaluation can be performed by the adversary as postprocessing. A changed key family or approximate decryption interface changes the game. The local profile is unestimated, and the algebra and numerical results leave security and failure-probability bounds open. [CKKS](https://eprint.iacr.org/2016/421), [Approximate decryption exposure](https://eprint.iacr.org/2020/1533)

## Encrypted CPU experiment and counterexamples

One 128-slot full-packing standard-ring ciphertext is refreshed using stock Lattigo. The fused path replaces only the last public SlotsToCoeffs factor with $AT$. The baseline finishes that native transform and applies a native double-hoisted application map. Both end at level 2 after normalization and satisfy the same complex-output tolerance. The raw fused path also passes at level 3. The implementation adapts the dependency and scale conventions of the existing `prune-fhe` fixture and uses Lattigo’s public matrix API for the factor substitution. [Prototype](../experiments/ckks/refresh.go), [Methods and measurements](../benchmarks/README.md)

The aligned case reduced suffix rotations 5→4 and measured suffix time 1.425→1.281 ms. The expanding case increased rotations 10→22 and suffix time 1.710→2.778 ms. The timings are medians of seven sample means. Roundoff precludes replacing this experiment with an exact ring identity. Composition across EvalMod or a rescale can change the function. [Counterexamples](rejected/batch-001.md)

## Review and open problems

Accept the algebra and bounded CPU result. Support expansion refutes unconditional savings. Sparse repacking, iterative refresh, cross-ring layouts, complex worst-case error, peak live memory, full scheme security, and implementation refinement remain open. A following batch can compare partial suffix fusion under a security-reviewed profile and inspect layout-specific benefit for batched prefill and KV-cache operations. [Independent review](reviews/batch-001.md), [Agenda](agenda.md)
