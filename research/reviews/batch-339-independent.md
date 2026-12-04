# B339 independent review · Charged scratch and residency intervals

Independent scope frozen December 4, 2026 KST at `488d951` against the B339 demand groups. In the fixed schedule every gadget requests each slab in its group once, all slabs have one size, and each miss can be served by one charged scratch slot in addition to C persistent slots. The candidate claim is that maximum achievable hits equal maximum cardinality of a set of consecutive-request half-open intervals with occupancy at most C. Test whether deleting a latest-finishing interval at each overload matches the tested nearest-next-gadget policy and attains this optimum. The question excludes changed demand groups, changed slab identities, and schedule-dependent scratch capacity. [Frozen B339 contract](../batches/339-prune-batch-slabs-spec.md)

## Feasible states and optimum within the reserved-scratch model

From old residents R and current demand D, any persistent exit E with `E ⊆ R∪D` and `|E| ≤ C` is feasible. Serve residents in `R∩D` first. Evict old residents outside E. Load each miss into the single active slot and promote it exactly when it belongs to E. The persistent occupancy never exceeds C. The total occupancy while serving a miss never exceeds C+1. These conditions are also necessary with no prefetch and one request per slab within each gadget.

For each slab, a hit at its next request `b` after request `a` requires retaining it across all exits `[a,b)`. Without prefetch there is no way to reacquire an evicted slab in that gap. Conversely, any set of such intervals with at most C active at every exit can be realized by the exit-state construction. Intervals ending at the current gadget pay a hit before the new intervals start. Each interval has the same saved key payload.

At the earliest over-capacity exit among surviving intervals, remove one active interval I with latest finish. If an optimum already omits I, the removal preserves it. Otherwise that optimum omits some other active J. Swapping I for J preserves feasibility. Before the conflict, the entire set of surviving intervals was within capacity. At and after the conflict, J ends no later than I, so it adds no load where I had ceased to be active. Repeating the exchange proves that the sweep retains a maximum-cardinality feasible set. Pages whose next use is the end-of-trace sentinel occupy spare slots and are removed before real future-use intervals. This is ordinary unweighted interval selection in the stated cache model.

## Independent checks

A separate forward demand-interval sweep reproduced hits and misses for all three traced schedules. An exhaustive forward exit-state enumeration agrees with the tiny case's minimum of 19 misses. Stock uploads are **6,960,082,583,552 B** against **7,306,959,912,960 B** for B337. The reduction is approximately 4.747%. B338's fixed-order policy costs 395 fewer slab misses and can retain all 192 slots between accesses. The frozen 5% gate fails despite the simultaneous cap of 191 persistent slabs plus one 4 MiB active slab. [B339 receipt](../../benchmarks/batch-339-prune-batch-slabs.json) · [Independent checker](../../experiments/review_b339_batch_intervals.py)

An additional favorable check allows all 192 slabs to stay resident across gadgets and ignores transient slot occupancy entirely. The resulting interval optimum is 1,658,947 misses or 6,958,128,037,888 B. Even this relaxed lower bound is 16,516,120,576 B above the 5% ceiling. Any 768 MiB implementation serving these same slab identities and demand groups with no prefetch has at most 192 persistent slots at a gadget boundary. It must therefore upload at least this much, even with flexible scratch use. Changes to the key identities, slab size, capacity, or demand groups remain outside the bound.

For the degree-two toy I independently used `(ae−bf, af+be)` for signed multiplication modulo `X²+1`, accumulated both key components for each limb, and computed the centered P quotient from the integer sum. The two visitation orders agree on their QP residues and the archived lowered output digest. This tests fixed digits and realized key material with one complete lowering. A native implementation still owes the sliced-key ABI, buffer lifetime, fused dispatch, and representative checks. No native execution, measured memory, or timing follows from either the model optimum or the toy.

Independent Python 3.12.12 checks passed on Darwin ARM64 under the local CPU allocator.

```sh
python3.12 -B -S -m experiments.review_b339_batch_intervals
```
