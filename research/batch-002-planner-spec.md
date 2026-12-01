# Batch 002 planner theorem targets

Frozen for this worktree before proof development on 2026-12-02.

## Exact schedules

Let \(S\) be the active support of one public linear transform in the cyclic group \(\mathbb Z/n\mathbb Z\). For each \(k\in S\) choose one baby offset \(b_k\) and set \(g_k=k-b_k\). Group masks by \(g_k\), pre-shift mask \(k\) by \(-g_k\), and rotate the product sum of each group by \(g_k\). Inactive slots in the assignment may use any valid split. For every slot vector the schedule equals direct diagonal evaluation by the existing Mollu.Diagonal.apply_grouped theorem.

For direct evaluation there is one rotation per distinct nonidentity baby offset and per distinct nonidentity giant offset, counted by role. The required key set is the union of both nonidentity sets. A split with fewer rotations and keys is possible on some supports. Search all assignments within a bounded exact state space, including the canonical and rebased families. Preserve cases where a compositional scheme uses the same or fewer keys and rotations.

## Level-aware graph planning

Model a sequence of public transforms at fixed levels and a fixed ring, slot layout, and decomposition profile. A required key at level \(\ell\) is represented by demand \(\ell+1\). Zero demand means no key. Store one key per offset at the greatest demanded level. The model assumes this key also serves lower levels with the same profile and that its byte price is nondecreasing as the demand increases.

- Mollu.Planner.demand_dominance. If map \(f\) is pointwise at most \(g\), joining each with the same future demand \(z\) by pointwise maximum preserves the dominance. For any price monotone in the demand of each offset, the total price of the joined \(f\) is at most that of the joined \(g\).
- The executable schedule search enumerates proposals and retains the least prefix rotation count for each equal joined demand map. Full results are the nondominated pairs of summed rotation count and modeled incremental key bytes. Incomparable key identities may not be discarded on the basis of their current byte totals.
- Composite comparisons use a declared set of direct key offsets and count actual path edges. Baby rotations may share a tree rooted at the same input. Giant paths over different ciphertexts cannot share edges in that model.

## Evidence

Compare optimized native Lattigo rotation schedules and custom arbitrary splits on the same complex CKKS function, input ciphertexts, modulus profile, scale, output levels, and public key superset. Include the 8-slot zero-active support and 16-slot zero-free support, plus a sequential graph whose key pricing depends on the levels. Check exact modular clear semantics independently and report numeric errors, key requirements, timing and allocation. The graph optimizer proves neither encrypted approximation bounds nor security for the exposed keys.
