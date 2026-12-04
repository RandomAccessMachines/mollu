# B337 public next-use helps at 32 GiB and misses the tight-cache gate

At the 768 MiB retained-key cap, active-level next-use saves 0.361% of stock-trace modeled uploads. Prefix-compatible next-use saves zero and raises the modeled peak overlapping resident and bypass payload by 16 MiB. Both miss the frozen 5% primary gate. At 32 GiB, prefix-compatible next-use saves about 64.35% against prefix-compatible LRU on the same stock trace. That supports a separate moderate-cap hypothesis, with the pinned runtime policy and B182 schedule decision unchanged. [Frozen contract](337-prune-key-next-use-spec.md) · [Exact receipt](../../benchmarks/batch-337-prune-key-next-use.json) · [B182 paired-giant replay](182-prune-session-trace.md)

| Stock trace · retained cap | Active LRU bytes | Active next-use bytes | Prefix LRU bytes | Prefix next-use bytes |
|---|---:|---:|---:|---:|
| 768 MiB | 7,333,400,805,376 | 7,306,959,912,960 | 7,626,804,953,088 | 7,626,804,953,088 |
| 32 GiB | 5,936,362,029,056 | 3,683,488,104,448 | 1,817,027,018,752 | 647,848,001,536 |
| 64 GiB | 5,936,362,029,056 | 1,272,396,644,352 | 50,725,912,576 | 50,725,912,576 |

The prefix-compatible bank fits in 64 GiB, so a policy change cannot eliminate its compulsory cold loads. The active representation keeps separate copies for each Q length. Its next-use reductions at 32 and 64 GiB are 37.95% and 78.57%. Each percentage compares an eviction change within its own representation. The cross-representation difference also changes the packed key shape. The prefix model assumes the original compatible ABI, including skipping inactive Q planes and addressing P with the source stride. No runtime or kernel was changed. [Pinned layout and policies](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/rnsckks/key_schedule.go)

All three traces contain 3,621 oversized bypasses at 768 MiB. They account for 4,581,287,264,256 upload bytes in each policy. Fitting misses first reserve room for the active key. An oversized miss keeps the archived explicit bypass behavior and pays its upload, with one separately recorded simultaneous key. The stock trace reaches 2,097,152,000 B of modeled combined payload for prefix LRU and 2,113,929,216 B for prefix next-use. The 768 MiB cap therefore describes the retained cache, with the explicit bypass allocation outside it. At 32 GiB there are no bypasses and both policies stay at or below the declared live payload cap. These are model payloads with no RSS, workspace, key load time, or PCIe claim. [Published P16 plan](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/security/results/stories-session/n18-packed-50bit-p16-plan.json)

The full replay uses the exact three stored stock, hoisted CSE and serial paired-giant traces. The 32 GiB prefix next-use result is 647,848,001,536 B on hoisted CSE and 646,539,378,688 B on serial paired giants, against 1,817,027,018,752 B for either unchanged prefix LRU schedule. The stronger policy contrast is therefore available independently of the B182 order change. At the tight cap the CSE prefix improvement is only 465,567,744 B, while the stock and serial-pair traces tie. Future uses come from the fixed public operator plans. A different workload with data-dependent control flow needs its own trace-availability contract. [Public trace archive](../../benchmarks/prune-pinned-session-key-traces.json.gz)

A five-access weighted example with key sizes 2, 1 and 1 at capacity 3 exposes the limitation of farthest-next-use. The next-use rule uploads six bytes, while exact enumeration under the same mandatory fitting admission finds five. The example and an oversized reservation example replay alongside all 36 real trace/cap/policy combinations. Variable-size caching has established stronger optimization methods. This workload result supplies no general optimality or novelty claim. [Berger, Beckmann and Harchol-Balter](https://arxiv.org/abs/1711.03709)

The Python counters match Prune's pinned Go simulator on all 36 tuples. The new prefix policy uses the pinned prefix mapping followed by the pinned next-use simulator in that independent check. The archived stock counters match the public plan and B182 verifies unchanged. The read-only Prune source check ran in scratch on macOS 27.2.1 arm64 with Go 1.25.2 and Python 3.12.12.

```sh
python3.12 -B -S -m experiments.replay_b337_prune_key_cache --verify
python3.12 -B -S -m experiments.replay_b337_prune_key_cache --verify \
  --prune-checkout ../prune-fhe
```
