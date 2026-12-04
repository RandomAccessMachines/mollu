# B338 slab streaming meets the modeled key cap and misses the upload target

A 4 MiB row-and-limb slab stream lowers modeled uploads on the stock trace by **4.770%** against B337's strongest active whole-key next-use policy. It stays inside the 768 MiB live key cap, including the active slab, while servicing all 3,621 operations that formerly needed the explicit oversized bypass. The frozen 5% upload gate still misses by 4,009 slab hits. Keep the memory result and reject this fixed traversal for advancement under the primary gate. [Frozen test](338-prune-key-slabs-spec.md) · [Exact receipt](../../benchmarks/batch-338-prune-key-slabs.json)

| Public trace | Whole-key active next-use bytes | Fixed slab-order bytes | Modeled change |
|---|---:|---:|---:|
| Stock | 7,306,959,912,960 | 6,958,425,833,472 | −4.770% |
| Hoisted CSE | 7,305,433,186,304 | 6,956,865,552,384 | −4.771% |
| Serial paired giants | 7,304,065,843,200 | 6,955,582,095,360 | −4.771% |

The stream visits every row, active Q plane and P plane, in pinned row-major Q-then-P order. Each page carries both key components for that row and actual prime. The two source components occupy separate ranges in the original packed layout. A slab implementation would gather those ranges directly from the expanded key and must avoid the original all-key staging allocation. The cache retains at most 192 pages, including a newly loaded page during consumption. Identities include the Galois operation, active Q shape, row and actual prime. No data are shared across active shapes. The stock stream has 1,823,114 page demands and 1,659,018 misses. Treating every page as cold gives exactly the total packed bytes of all separately demanded original keys. The smaller uploaded amount can therefore be attributed to page reuse, including on formerly bypassed operations. [Pinned key packing, decomposition and lowering](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/rnsckks/keys.go)

For equal-size pages, compulsory active admission and a fixed sequential demand stream, farthest-next-use is the minimum-miss offline rule. A small independent exhaustive cache-state calculation checks the implementation on grouped page demands. Under this paging model, changing eviction alone cannot recover the missing 4,009 hits. That bound does not apply to a different within-gadget traversal, other slab sizes, or cross-shape key identity. [Bélády, 1966](https://doi.org/10.1147/sj.52.0078) · [B337 whole-key controls](337-prune-key-next-use.md)

The 768 MiB figure counts only live key coefficients. At the maximum 64 Q and 16 P limbs the pinned full digit arrays use 640 MiB and the two-component QP accumulator 320 MiB. The model also records 32 MiB of decomposition source scratch and a 32 MiB centered P tail per lowering call. These scratch lifetimes need their own allocation plan. The original source-cap coefficient model is 50,725,912,576 B, and one paired-component staging buffer would cost another 4 MiB of host memory. A literal one-dispatch-per-slab implementation would service over 1.8 million logical invocations, compared with 10,547 whole gadget operations on the stock trace. Dispatch aggregation and transfer overlap require measured implementation evidence. No device, timing or actual RSS claim follows from the payload model.

The exact N8 fixture uses three Q limbs, two P limbs and digit groups of sizes two and one. It checks 80 QP accumulator coefficients against independent integer negacyclic products and all 48 lowered Q coefficients using one complete centered P division for each component. An explicit rounding witness yields one if the completed sum is lowered and zero if its two rows are lowered separately. The streamed claim is conditional on the same digit values, key coefficients, representation and final lowering. There is no new encrypted scheme or full backend equivalence proof. [Full RNS CKKS precedent](https://eprint.iacr.org/2018/931)

Executed on macOS 27.2.1 arm64 with Python 3.12.12 under cooperative local leases. The exact public basis and key source were checked read-only against the Prune pin. No sibling changes were made.

```sh
python3.12 -B -S -m experiments.replay_b338_prune_key_slabs --verify
python3.12 -B -S -m experiments.replay_b338_prune_key_slabs --verify \
   --prune-checkout ../prune-fhe
```
