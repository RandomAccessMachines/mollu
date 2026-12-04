# B345 · Bounded synchronous CPU descriptors preserve native rotations

The reserved-slot prototype matched native Lattigo ciphertexts bit for bit on all 20 rotations across two fresh key draws. It executes actual CKKS arithmetic at N=1024 with B340's exact ordered 64-Q/16-P basis. A longest request uses 320 slabs. The candidate owns 192 slots, including its active reserve. The same two expanded source keys supply both arms. This qualifies the synchronous ownership and arithmetic contract for a backend prototype. [Original freeze](345-cpu-descriptor-spec.md) · [Source](../../experiments/ckks/prefix_slab_batch_test.go) · [Native receipt](../../benchmarks/batch-345-cpu-descriptors.txt)

The original eight-call deck passed every native arithmetic and rotation check in its first draw but had zero persistent evictions. It stopped at the coverage gate before draw two. The separately frozen two-call extension retains the same cap, inputs and arithmetic. It exercises 147 persistent evictions per draw and makes the next call consume the newly filled persistent slots. [Original failure receipt](../../benchmarks/batch-345-cpu-descriptor-initial.txt) · [Coverage freeze](345-cpu-descriptor-coverage-spec.md)

| Result per draw | Observed |
| --- | ---: |
| Paired-limb slab terms | 1,639 |
| Hits / misses | 608 / 1,031 |
| Cross-prefix Q / P hits | 273 / 144 |
| Hit / miss batches | 22 / 36 |
| Evictions / owner swaps | 147 / 307 |
| Peak occupied slots / slots owned at exit | 192 / 160 |
| Equal QP accumulator words | 1,067,008 |
| Equal lowered Q words | 739,328 |
| Checked complex output slots | 5,120 |

B344's independent list replay predicts the same hit, miss, batch, eviction, swap and peak counts for the extended deck. The Go test first consumes resident hits, then borrows exact paired-component key slices and native digits in active batches. It sums into one QP accumulator and calls `ModDown` once. The reference keeps the lazy gadget output untouched for lowering and uses a separate copy to compare canonical residues. Body addition and the native NTT permutation produce the full rotation, checked against `Automorphism` on the same input and realized key. The independent slot reference checks the rotation direction and finite maximum complex error at most `1e-5`. The poison test places a valid descriptor before a stale one and confirms rejection before either destination changes. [B344 model](344-prune-reserved-batch.md) · [B342 native and address correspondence](342-prefix-slab-native.md)

| Actual named allocation or copy boundary | Bytes per draw |
| --- | ---: |
| Candidate key slots, including the active reserve | 3,145,728 |
| Two expanded Lattigo source keys retained by the fixture | 10,485,760 |
| Candidate staged key copies accumulated across all misses | 16,891,904 |
| CPU descriptor backing | 5,376 |
| Candidate native digit arrays at the largest call | 2,621,440 |
| Candidate two-component QP accumulator at the largest call | 1,310,720 |
| Active input or one Q output buffer at the largest call | 1,048,576 each |

The candidate uses a lowered intermediate and a separate permuted output. The original ciphertext, native evaluator pools, control allocations, and scheduling metadata have separate lifetimes. The three-MiB arena excludes all of them. A full active key packed separately would require five MiB for the largest request. Stock Lattigo instead reads its expanded source directly. These buffer counts and staged CPU copies establish neither process-peak savings nor device transfer speed. The test-only descriptors carry Go slice headers and an epoch; their observed backing size is distinct from B344's modeled 16-byte device descriptors. Device integration still requires an additive kernel contract and a bounded lowering path. The pinned Prune whole-key `GadgetPrefix` writes a fresh accumulation. The prototype establishes the scheduling and phase prerequisite for changing that interface. [Pinned CPU contract](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/rnsckks/cpu.go)

The differential and existing B342 control executed on macOS 27.2.1 ARM64 with Go 1.25.2 and Lattigo 6.2.0 under verification lease `21c37ef1-9d6b-4755-a322-80a5fc159069`. Fixed slots and plans are public. Secrets, encryption masks, and key material use fresh native randomness. The code under test is `1fd6f760af1c09542b732adbeec1054791e7e742`. The shared address result remains the existing natural-number Lean theorem. This round adds Go correspondence evidence for accumulation, lowering and lifetime behavior on the tested fixture. The small test parameters provide no security assessment. Performance and complete operator-chain effects remain unmeasured.

The independent macOS rerun reproduced the native and stale-descriptor checks. Both focused B345 tests also ran in a local Ubuntu 24.04 ARM64 container after cross-compilation with Go 1.25.2. That separate run used the read-only basis archive and cooperative lease `1021f721-0085-440a-b39a-328a02ad7f1b`. Its ELF binary and local output digests are `e32b472d7e541ec91772b6b5ecf075b5247774b7016ae2a5f1c3ee30b22121f8` and `e7829d61cff3c8953b22dbc15bbbf207151d10b274a9134fbe6ddff863a4ff1f`. [Independent rerun](../reviews/batch-345-independent.md)

```sh
python3.12 -B tools/research_resources.py run --owner mollu-b345-cpu-descriptors \
  --kind verification --cpu 1 --ram-mib 1200 --scratch-path . --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off \
  go -C experiments/ckks test -run '^TestNative(ReservedSlab(Switch|RejectsStaleDescriptor)|PrefixSlabSwitch)$' -count=1 -v
```
