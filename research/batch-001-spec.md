# Batch 001 theorem targets

The main statements were frozen before proofs on 2026-12-01. Reviewed extensions are listed below.

## FHE-001 · A cyclic support test for refresh-boundary fusion

Let $G$ be a finite abelian group of offsets, $R$ a semiring, $x:G\to R$, and $A,T:G\to G\to R$ public diagonal tables. Entry $A_u(i)$ multiplies $x(i+u)$ on the left.

- `Mollu.Diagonal.apply_compose`. For every $x,i$, applying $C_k(i)=\sum_u A_u(i)T_{k-u}(i+u)$ equals applying $A$ after $T$. Preserve multiplication order. The CKKS instance uses cyclic offsets and replaces a post-EvalMod factor only.
- `Mollu.Diagonal.apply_grouped`. For every assignment $k=g(k)+b(k)$, applying the cyclic table by grouping by $g$, shifting masks by $-g$, then rotating each group by $g$ equals direct application.
- `Mollu.Diagonal.compose_support_subset`. The active offset set of $C$ lies in the sumset of the active offset sets of $A,T$. Support means a diagonal has a nonzero coefficient in at least one row. The containment allows cancellation.
- `Mollu.Diagonal.compose_supported_on_subgroup`. Two operations supported on the same additive subgroup compose within that subgroup.
- `Mollu.Diagonal.card_le_two_set_capacity`. A one-layer decomposition of $m$ active offsets into sums of baby and giant offsets needs $m\le |B||H|$. Even if identity is absent in either set, $m\le (r_b+1)(r_g+1)$ when $r_b,r_g$ count nonidentity rotations in the two roles. Count the roles separately and key storage as the union of distinct offsets. The nonidentity corollary has its own interface `card_le_rotation_capacity`.

Compare standalone double-hoisted baby-step giant-step (BSGS) plans with the same input, application semantics and output accuracy threshold. Exercise subgroup alignment and a noncancelling support expansion. Normalized runs must use matching ciphertext level, scale and slots. Fused precomputation is public. Leave approximation domains, equivalent precision and key assumptions as separate obligations.

## FHE-002 · The obstruction to matrix-secret polynomial evaluation

For an arbitrary unital semiring $R$, define $\operatorname{phase}_s(a,b)=a+bs$. Interpret coefficient convolution of two affine objects as a formal polynomial of degree two evaluated with coefficients on the left.

- `Mollu.Affine.phase_mul_iff_central`. For each $s$, naïve convolution agrees with the product of phases for all affine operands if and only if $s$ commutes with every element. Prove the converse by an explicit family of operands.
- `Mollu.Affine.phase_leftMul`. Public left multiplication by $P$ of each coefficient stays in the affine representation with phase $P\operatorname{phase}_s(c)$ over any semiring.
- `Mollu.Affine.phase_rightMul_conjugated`. For a public unit $P$, right multiplication of both coefficients by $P$ evaluates to $\operatorname{phase}_s(c)P$ under $P^{-1}sP$. Exposure of related-key material requires a separate security argument.
- `Mollu.Affine.matrix_noncentral_counterexample`. $2\times2$ matrix units over $\mathbb{Z}/31$ give a noncommuting pair.

These statements concern a candidate with matrix coefficients. Compare the obstruction with actual matrix-native Gentry–Lee.

## FHE-003 · Public precision selection with restored-depth constraints

Let a nonnegative integer error bound in fixed units propagate by $E\mapsto gE+b$, with conservative integral gain $g$ and nonnegative local error $b$. Catalog entries give an additive refresh error, restored depth, and public cost. An acceptable mode must satisfy both a future depth demand and an output error budget after applying the composed suffix to incoming plus local refresh error.

- `Mollu.Precision.envelope_correct`. Applying the composed affine envelope to an initial bound equals successively applying each stage.
- `Mollu.Precision.trace_bounded`. For every valid bounded trace satisfying the local recurrence and every incoming bound dominating its observed error, the final error is at most the composed envelope.
- `Mollu.Precision.fits_iff_allowance`. Feasibility agrees with the public integer allowance test, including zero suffix gain and the case in which incoming error already exceeds the output budget.
- `Mollu.Precision.select_correct`. For any finite catalog, selection returns none precisely if no mode is feasible. A returned mode belongs to the catalog, is feasible, and has least declared cost among feasible modes.

Bounds must be supplied for the specific approximation domains and ciphertext profiles before using the planner on encrypted computation.

## FHE-004 · Shared-mask evaluation-key refutation

In a commutative ring, a rejected two-row gadget proposal publishes $b_i=-as+B^it+e_i$ for $i=0,1$ with an identical public mask $a$. Error bounds and mask derivation are distinct premises.

- `Mollu.MaskReuse.difference`. Subtracting rows removes the masking secret exactly, leaving $(B-1)t+e_1-e_0$.
- `Mollu.MaskReuse.unique_bounded_digit`. If $d>4E$ and two integer messages fit the same lifted difference with individual error difference bounded by $2E$, those messages coincide. In an odd modulus $q>2(dM+2E)$, centered lift is exact for message coefficients bounded by $M$. The lift is `centered_bounded_digit`.
- `Mollu.KeySwitch.phase_switch`. In the ordinary gadget phase model with specified row phases and exact decomposition, switching introduces precisely the sum of digit-multiplied row errors. Security is a separate property.

Exhaust the public finite model $R=(\mathbb{Z}/31)[X]/(X^2+1)$, $B=7$, ternary secrets and coefficient error bound 1. Check payload recovery and explicit alternate-root rejection. The conclusion concerns the identical-mask distribution.

## Reviewed extensions

- **FHE-001.** `compose_support_eq_of_unique` proves exact sumset support if every offset in the sumset has a unique supported pair and each pair has at least one slot with nonzero coefficient product. `fusion_error_le` bounds an explicitly perturbed real slot evaluation, row by row.
- **FHE-002.** `Mollu.Tensor.sub_mod_zero_iff` characterizes equal exponent pairs in an axis of length $d$. `Mollu.Tensor.constantCoeff_eq_matmul` equates the constant coefficient contraction with $AB^T$ when $B$ is already reindexed for the reciprocal axis. The full GL encoding and basis changes are outside these interfaces.
- **FHE-004.** `round_bounded_digit` directly verifies integer rounding of the lifted difference for $d>4E$.
- **FHE-005.** `Mollu.Diagonal.apply_rebased` preserves the exact grouped map under the public change $(b,g)\mapsto(b+\delta,g-\delta)$. `Mollu.Diagonal.card_fresh_keys` expresses additional distinct keys as total role cardinality minus cache hits in each role and overlap outside the cache. Identity is in the known set when using the formula for rotation keys.

The next fusion hypothesis examines partial suffix factorization with an explicit whole-workload key union. Full fusion support expansion supplies a falsifier for any policy that always prioritizes fewer layers.

## Supplemental finite security target · FHE-004

For two integer coefficient residues from identical-mask rows, `Mollu.MaskReuse.recover_residues` should recover the original bounded coefficient from the public residues under the same no-wrap and error-spacing inequalities. `Mollu.MaskGame.balanced_challenge_count` should count the exact winning outcomes of the balanced zero-versus-square game with any fixed public mask, uniform ternary secret and independent uniform ternary errors. The denominator is the number of equally likely input tuples. The target is 1377 wins in 1458 draws, which is $17/18$. This statement concerns a statistical toy game.
