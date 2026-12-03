# Batch 181 · Scheduling Prune’s trained W1 and W3

Prune Optimization and Mollu Integration tested whether full
baby-major traversal reduces live ciphertexts after common
subexpression elimination (CSE). The comparison uses the public
Prune revision `92f74869e20f9c9b07b7cb6cd7938004769234ed` and
its published 41-level, 50-bit target-ring plan. The scratch
driver rebuilds the plan from archived options and the pinned
Stories260K checkpoint. It starts at the first layer's `rms_mlp`
output for the second token with 512 slots, level 13, and
`log2(scale) = 49.99999912799436`. It compares both projections
alone and the complete cut through the model's SwiGLU consumer.
[Pinned plan](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/security/results/stories-session/n18-packed-50bit-p16-plan.json) ·
[Pinned lowering](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/compiler/linear.go)

## Structural rejection and surviving schedule

Use the actual 235 nonempty diagonals in each trained 64-to-172
projection, grouped by BSGS baby width 16. Fourteen groups per
projection use all sixteen babies. A full baby-major traversal
starts all 28 groups on its first baby and finishes none.
The traversal needs at least 28 separately retained group
states with this accumulator representation and no recomputation.
The actual graph peaks at 34 live ciphertexts. CSE and the pinned
compiler's memory scheduler already peak at 21 for the projection
pair and 24 through SwiGLU. Close the full baby-major proposal.

Serial paired giants keep the baby rotations for their future
consumers. For each giant, finish the W1 group and fold it into its
output prefix, then finish W3 for the same giant. This pairs the
two uses of that giant key without opening every group at once.
The test preserves operand associations, shapes, scales, levels,
and the two final projection rescales. It compares all 512 lanes
against direct clear W1/W3 products and obtains bit-identical
plain-interpreter outputs across schedules, including the unchanged
SwiGLU. Every CSE variant executes 43 modeled rotations with 29
key identities, 470 plaintext products, and 468 adds in the two
projections. Hoisting can share the 15 compatible baby
decompositions with a 60 MiB active digit payload in this basis.
The experiment models that access order and retains the actual
hoisted backend as the next execution control.
[Source](../../experiments/quantized/testdata/prune/pinned_w1w3_schedule_test.go.txt) ·
[Prune hoisted evaluator](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/lattigo/evaluate.go)

| Order | Projection live peak | Through SwiGLU live peak | Through SwiGLU arena |
| --- | ---: | ---: | ---: |
| CSE with pinned memory scheduler | 1,172 MiB | 1,260 MiB | 2,262 MiB |
| Full baby-major | 1,904 MiB | 1,904 MiB | 3,178 MiB |
| Serial paired giants | 1,176 MiB | 1,176 MiB | 2,450 MiB |

These are coefficient and arena models at N=262,144. With Q14
and native working P16, an active packed rotation key is 120 MiB.
All CSE paths require the same 29 identities. A cold prefix-LRU
with capacity for eight such keys simulates 43 to 29 rotation
uploads for the two projections. Including the SwiGLU relinearizations
at their active prefixes gives 5,384 to 3,592 MiB of modeled uploads.
Both plans tie at a 15-key capacity through SwiGLU. The experiment
uses isolated cut prefixes and one bounded cache policy. Full-session
prefixes and intervening accesses can change the result. The smaller
live set and larger arena favor different deployment constraints.
The evidence covers structural and plaintext runs. Actual encrypted
outputs, online allocations, key uploads, timings and CUDA behavior
remain open at N=262,144.
[Raw structural receipt](../../benchmarks/prune-pinned-w1w3-schedule.txt)

## Reproduction and next gate

The public checkpoint and tokenizer SHA-256 values are
`b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696`
and `e6e45b754b603ab1fb1a31e59c1ebbee92a789504c3ddf6debb6bd3c106222d6`.
Run with macOS ARM64 and Go 1.25.2 or a compatible Go installation.
The log retains the original plaintext and structural fixture output
with the local admission line excluded. The initial compilation
caught a diagnostic slice type mismatch and the displayed run uses
the corrected fixture. Compare the logged records separately from
the ordinary Go test durations.

```sh
export B181_ASSETS=/path/to/pinned/assets
mkdir -p .check
scratch=$(mktemp -d "$PWD/.check/prune-w1w3.XXXXXX")
mkdir "$scratch/source" "$scratch/tmp"
git -C ../prune-fhe archive 92f74869e20f9c9b07b7cb6cd7938004769234ed | tar -x -C "$scratch/source"
cp experiments/quantized/testdata/prune/pinned_w1w3_schedule_test.go.txt \
  "$scratch/source/models/calibration/b181_test.go"
python3 tools/research_resources.py run --owner prune-w1w3 --kind verification \
  --cpu 2 --ram-mib 3072 --scratch-path "$scratch" -- \
  env GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=2 GOMEMLIMIT=2GiB \
  GOTMPDIR="$scratch/tmp" go -C "$scratch/source" test -p 2 -timeout 30s -count=1 -v \
  ./models/calibration -run '^TestB181RealProjectionSchedules$'
```

The [B182 replay](182-prune-session-trace.md) tests the full public
session with its backing prefixes, refresh, and feedback. The
next execution gate for a surviving schedule is encrypted output
equality and an actual resource measurement through the consumer.
[Handoff and acceptance](../handoffs/compact-attention-and-ckks.md) ·
[Independent scope review](../reviews/coordinated-batches-178-182.md)
