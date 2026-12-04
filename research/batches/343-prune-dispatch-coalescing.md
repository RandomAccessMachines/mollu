# B343 · Pending slab overwrites limit dispatch coalescing

The guarded 32-descriptor batch lowers stock modeled arithmetic calls by **35.20%**, below the frozen **90%** threshold. It keeps B340's slab demand stream, uploads, cache decisions and 768 MiB live key payload. An unavoidable boundary count shows even an unlimited descriptor list can save at most **36.06%** on stock under those same slot and ordering constraints. Close this batch policy and retain the separate B340 upload result. [Frozen comparison](343-prune-dispatch-coalescing-spec.md) · [Exact receipt](../../benchmarks/batch-343-prune-dispatch-coalescing.json)

| Public trace | Immediate arithmetic calls | Batched arithmetic calls | Mandatory lower bound | Unchanged slab uploads |
| --- | ---: | ---: | ---: | ---: |
| Stock | 1,823,114 | 1,181,412 | 1,165,692 | 1,233,577 |
| Hoisted CSE | 1,822,664 | 1,180,815 | 1,165,099 | 1,233,138 |
| Serial paired giants | 1,822,664 | 1,180,399 | 1,164,680 | 1,232,880 |

On stock, 1,155,243 batches flush on an overwrite of a slot still referenced by a pending descriptor. Another 15,827 reach the limit, and 10,342 flush at a gadget exit. The count follows from the prescribed victim order. The replay independently reproduces the archived hit, miss, eviction, upload and cap counters and publishes a digest of the ordered page/victim events. [B340 fixed cache](340-prune-cross-prefix.md) · [B343 event digests](../../benchmarks/batch-343-prune-dispatch-coalescing.json)

The lower bound counts 1,155,145 adjacent stock references within gadgets where the second upload overwrites the first page's slot. Under the fixed demands and one physical copy per resident page, arithmetic for the first reference must finish before that overwrite. Arithmetic for the second requires its new page. Every such pair therefore lies in different batches. Adding one batch per nonempty gadget gives the bound. This is a restriction of the frozen order, unchanged cache slots, direct slot references and separate uploads. It leaves different eviction or operation order, extra buffering, and fused streaming execution outside the result.

The independent review also proves minimum calls for each fixed descriptor capacity under contiguous dispatch. A feasible interval keeps every referenced slot generation live and allows feasible subintervals. Replacing the first interval of an optimal partition with the longest feasible prefix and trimming the crossed interval preserves a partition with at most the original number of calls. The fixed-event scope leaves protected storage and changed access order open. [Independent proof and replay](../reviews/batch-343-independent.md)

Each stock miss retains one 4 MiB key upload and a two-range host gather into one 4 MiB staging buffer. The model charges 5,173,996,945,408 B of source reads and that same amount of staging writes, separately from device transfer. The batch adds one 16-byte descriptor per demand, or 29,169,824 B of descriptor traffic in 1,181,412 table uploads. The descriptor table occupies at most 512 B on each side beyond the key payload. Under separate table uploads, the combined arithmetic and transfer invocation count rises by 539,710 despite fewer arithmetic calls. This gives no implementation or latency claim. [Separate gather, descriptor and key accounting](../../benchmarks/batch-343-prune-dispatch-coalescing.json)

An independent future-use scan checks all 38 events of a small multi-prime workload. Delaying references with descriptor limits 2 and 32 gives the same 184 QP accumulator words and 104 lowered words in each run as immediate signed-negacyclic accumulation and one centered P quotient. In the first unsafe overwrite, slot two changes from prime 89 to prime 73. Its first-component words change from `[47,51,74,37]` to `[60,27,66,40]`. Omitting the pre-overwrite flush triggers the stale-generation check. A real device would additionally need to enforce completion before reusing the slot and descriptor table. [Exact arithmetic and lifetime witnesses](../../benchmarks/batch-343-prune-dispatch-coalescing.json)

The byte-identical replay passed on macOS ARM64 with Python 3.12.10 under cooperative lease `1fbfaa28-7873-4d11-a586-97bf84d9d75f`. No device execution, timings or changes to Prune FHE were made. A follow-up targeting large call-count reductions would need to combine arithmetic with the streaming transfer mechanism, or change the cache or request schedule and remeasure the byte trade-off. Increasing the descriptor limit alone cannot reach the current target.

```sh
python3.12 -B -S -m experiments.replay_b343_prune_dispatch --verify
```
