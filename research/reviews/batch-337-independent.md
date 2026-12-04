# B337 independent review · Next-use key replay

Reviewed freeze `288ea1f` and result `07ad876` against Prune `92f74869e20f9c9b07b7cb6cd7938004769234ed`. Source SHA-256 `a1b379e1b358fc792ab421999b314d52161eefacd19b6e800c421535cccda947` matches the bound `key_schedule.go`. The pinned Go scratch replay agreed on all 36 trace/cap/policy tuples. I separately used queues of future indices and an insertion-ordered live bank to reconstruct the 12 stock endpoints, their bypass traffic and their maximum simultaneous retained-plus-bypass payload. [Frozen comparison](../batches/337-prune-key-next-use-spec.md) · [Exact receipt](../../benchmarks/batch-337-prune-key-next-use.json) · [Pinned Go simulator](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/rnsckks/key_schedule.go)

| Stock trace | LRU modeled upload bytes | Next-use modeled upload bytes | Reduction |
| --- | ---: | ---: | ---: |
| 768 MiB active | 7,333,400,805,376 | 7,306,959,912,960 | 0.36055% |
| 768 MiB prefix-compatible | 7,626,804,953,088 | 7,626,804,953,088 | 0% |
| 32 GiB active | 5,936,362,029,056 | 3,683,488,104,448 | 37.95041% |
| 32 GiB prefix-compatible | 1,817,027,018,752 | 647,848,001,536 | 64.34571% |

The primary 5% comparison is within each representation at 768 MiB. Both miss it. Active next-use saves 26,440,892,416 B. Prefix next-use ties on uploads and increases overlapping payload from 2,097,152,000 to 2,113,929,216 B. The cap applies to retained keys. Each fitting miss first evicts enough entries to reserve its payload. An oversized miss pays for itself and leaves the retained bank intact. At this cap all four stock paths have 3,621 oversized misses and 4,581,287,264,256 bypass upload bytes. At 32 GiB there are no bypasses. The 64 GiB prefix-compatible bank fits, so its two cold policies tie. [B337 findings](../batches/337-prune-key-next-use.md)

`ActiveNextUse` is already present in the pinned Go trace simulator. The pinned runtime uses active-level LRU. Prefix next-use replays after substituting the largest backing that individually fits for each compatible key identity. It assumes inactive Q planes can be skipped and P remains addressable with the source stride. The 32 GiB result is conditional on that representation and public future-use trace. It measures no GPU upload, kernel or allocator behavior, or process residency. The `A,B,C,B,A` counterexample also rules out universal weighted-byte optimality for mandatory fitting admissions. With sizes `2,1,1` and cap 3, evicting A at C incurs six uploaded bytes, while evicting and reloading B costs five.

The independent counters and read-only pinned Go check passed on Darwin ARM64. [B182 trace provenance](../batches/182-prune-session-trace.md)

```sh
python3.12 -B -S -m experiments.replay_b337_prune_key_cache --verify \
  --prune-checkout ../prune-fhe
```
