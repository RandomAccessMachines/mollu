# B339 resident-first gadget scheduling loses to fixed-order slab paging

Serving resident slab hits first while reserving a charged scratch slot raises modeled uploads on each pinned trace relative to B338's fixed order. The stock trace still saves **4.747%** versus B337's whole-key active next-use. It misses the unchanged 5% target. Both 4 MiB slab paths respect the 768 MiB active-plus-retained key cap. Keep the B338 fixed-order result as the stronger tight-cache slab control. [Frozen comparison](339-prune-batch-slabs-spec.md) · [Exact result](../../benchmarks/batch-339-prune-batch-slabs.json)

| Public trace | Fixed-order slab bytes | Resident-first slab bytes | Extra bytes |
|---|---:|---:|---:|
| Stock | 6,958,425,833,472 | 6,960,082,583,552 | 1,656,750,080 |
| Hoisted CSE | 6,956,865,552,384 | 6,958,522,302,464 | 1,656,750,080 |
| Serial paired giants | 6,955,582,095,360 | 6,957,234,651,136 | 1,652,555,776 |

The new policy consumes all prior-resident demanded pages before any eviction. It chooses at most 191 persistent pages from the prior residents and demanded pages with the nearest next public gadget use. A missed page occupies the charged scratch slot until consumed. It becomes persistent only if selected in the exit set. This ordering proves the state transition feasible without prefetch or transferring any previously served hit again. The model checks the actual active occupancy at every requested slab. There are 395 additional stock misses relative to the fixed order, which can use all 192 slots as persistent between requests. This comparison changes both within-gadget order and the reservation policy, so it does not isolate which feature accounts for the difference. The earlier B338 fixed-stream minimum-miss argument applies to that sequential stream. [B338 cap and model](338-prune-key-slabs.md)

The independent small exit-state optimizer enumerates every feasible persistent subset and finds 19 misses for its complete tiny batched trace under the charged scratch rule. The tested group policy also has 19 misses, while fixed-order paging with four persistent slots has 18. The separate exact ring witness reorders row/limb terms with unchanged digits and key coefficients. Both components give the same integer negacyclic accumulator modulo QP and the same Q coefficients after one complete centered P lowering. The full traces process the same 1,823,114 stock slab occurrences as B338. A literal slab-per-kernel implementation would still have that many logical dispatches. Outside-cap digit, accumulator, scratch and original key inventories are unchanged in the model.

The independent interval replay establishes minimum misses under the fixed 191-persistent-slot reservation for all three traces. A retained slab hit selects a consecutive-demand interval, and a feasible selection has overlap at most 191. Discarding the latest-finishing interval at each earliest overload preserves a maximum-cardinality selection. This bound is specific to uniform slabs, fixed demand sets, the dedicated active slot and demand-only loading. [Independent review](../reviews/batch-339-independent.md)

Close this resident-first policy under the 768 MiB gate and preserve the separate 32 GiB policy result from B337. This is a public model with the pinned active-shape identities. No backend, timings, real memory or GPU evidence changed, and Prune's working tree was left intact. [B337 moderate-cache result](337-prune-key-next-use.md)

Reproduced locally on macOS 27.2.1 arm64 with Python 3.12.12 under a cooperative CPU lease.

```sh
python3.12 -B -S -m experiments.replay_b339_prune_batch_slabs --verify
```
