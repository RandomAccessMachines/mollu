# Batch 182 · Serial paired giants in Prune’s full key trace

The B181 paired-giant order passes the preregistered structural
gate. It saves 4,005,560,320 modeled upload bytes, or 0.053% of the
full trace, at the published 768 MiB cache budget. The larger
budgets tie. The local cache benefit survives, with a modest
effect on the complete session. Keep the schedule eligible for
a small encrypted differential under tight residency. Keep the
current compiler default and prioritize the larger measured
research opportunities.
[Preregistered gate](182-prune-session-trace-spec.md) ·
[Machine-readable endpoints](../../benchmarks/prune-pinned-session-key-endpoints.json)

## What the replay covers

Use the published Prune commit
`92f74869e20f9c9b07b7cb6cd7938004769234ed` and its native p16
three-position plan at modeled N=262,144. Start each cache
once, then carry it through all three decodes, two feedback
graphs, and the native refresh access sequences. The scratch
test reproduces the published checkpoint, parameter, graph,
calibration, and contract identities, all 10,547 stock native
gadget accesses, and the archived cache counters.
[Published plan](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/security/results/stories-session/n18-packed-50bit-p16-plan.json) ·
[Native schedule planner](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/models/calibration/session_resource_schedule.go)

Both arms apply CSE only to the first-layer, second-token
`rms_mlp` to `swiglu` cut and materialize the same baby outputs
in the modeled hoist. The control uses the pinned memory
scheduler. The candidate orders the giant steps as in B181.
Both preserve the exact source key caps and the 50,725,912,576 B
prefix backing. Their multisets match in all 10,532 active
`(Galois, Q prefix)` accesses. The trace differs in a 34-entry
segment between an identical 2,856-entry prefix and 7,642-entry
suffix. CSE removes 15 repeated Q14 baby accesses from stock in
both arms. The selected cut preserves all 512 plaintext outputs
and the planned output metadata. [B181 schedule](181-prune-fanout.md) ·
[Public access traces](../../benchmarks/prune-pinned-session-key-traces.json.gz)

| Prefix-LRU cache | Control uploads (B) | Serial-pair uploads (B) | Evictions |
| --- | ---: | ---: | ---: |
| 768 MiB | 7,621,889,228,800 | 7,617,883,668,480 | 6,156 → 6,140 |
| 32 GiB | 1,817,027,018,752 | 1,817,027,018,752 | 1,927 → 1,927 |
| 64 GiB | 50,725,912,576 | 50,725,912,576 | 0 → 0 |

The position-one IR arena grows by 100 MiB. Position two
still fixes the 46,137,344,000 B arena maximum for both plans.
Modeled borrowed-value liveness stays at 11,538,530,304 B and
the managed base at 13,147,045,888 B. The separate arena and
preflight models make different allocation assumptions. The
results are CPU structural and plaintext replay with modeled
cache traffic. Actual ciphertext equality, hoisted scratch,
memory, upload, and timing await execution.
[Raw modeled replay](../../benchmarks/prune-pinned-session-key-trace.txt) ·
[Independent review](../reviews/coordinated-batches-178-182.md)

## Reproduction

The test uses the pinned [B181 assets](181-prune-fanout.md#reproduction-and-next-gate).
The exact replay was run on macOS ARM64 with Go 1.25.2,
two declared CPU slots and a 3 GiB cooperative RAM reservation.
The capture patch inserts two scratch-only observers on the
pinned planner. Use a new isolated archive for each run.
The decompressed published trace SHA-256 is
`3dc58c843b815256b9451ce0d8773fa04344a837cb887e60deb85d649bd019d5`.

```sh
export B182_ASSETS=/path/to/pinned/assets
mkdir -p .check
scratch=$(mktemp -d "$PWD/.check/prune-session-trace.XXXXXX")
mkdir "$scratch/source" "$scratch/tmp"
git -C ../prune-fhe archive 92f74869e20f9c9b07b7cb6cd7938004769234ed | tar -x -C "$scratch/source"
fixtures="$PWD/experiments/quantized/testdata/prune"
cp "$fixtures/pinned_w1w3_schedule_test.go.txt" "$scratch/source/models/calibration/b181_test.go"
cp "$fixtures/pinned_session_trace_test.go.txt" "$scratch/source/models/calibration/b182_test.go"
(cd "$scratch" && python3 "$fixtures/pinned_session_trace_capture.py.txt")
python3 tools/research_resources.py run --owner prune-session-trace --kind verification \
  --cpu 2 --ram-mib 3072 --scratch-path "$scratch" -- \
  env B182_OUT="$scratch" GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=2 GOMEMLIMIT=2GiB \
  GOTMPDIR="$scratch/tmp" go -C "$scratch/source" test -p 2 -timeout 65s -count=1 -v \
  ./models/calibration -run '^TestB182PinnedNativeSessionTrace$'
cmp benchmarks/prune-pinned-session-key-endpoints.json "$scratch/endpoints.json"
gzip -dc benchmarks/prune-pinned-session-key-traces.json.gz | cmp - "$scratch/traces.json"
python3 -B -m experiments.replay_prune_session_trace \
  --plan "$scratch/source/security/results/stories-session/n18-packed-50bit-p16-plan.json"
```
