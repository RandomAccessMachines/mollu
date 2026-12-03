# Batch 221 · The smaller three-field receiver preserves the encrypted residual

Two physical N=8,192 panels at fields **1,249, 1,409 and 1,601** recovered all **2,048** projection and all **2,048** encrypted-skip residual features in one fresh native draw. The three signed CRT arrays match both independently issued B219 four-field draws exactly. The maximum decoded projection and residual errors relative to the original clear model are `3.127031e-4` and `3.055079e-4`, below the unchanged `5e-4` gate. The exact guard motivating this tuple also passes. Preserve B219's original three-field capacity failure and qualify this different tuple at the prepared receiver boundary. [Frozen protocol](221-split-residual-spec.md) · [Exact guard](../../benchmarks/batch-221-split-residual-preflight.json) · [Native receipt](../../benchmarks/batch-221-split-residual-raw.json)

For 16 queries the subring needs 32 roots of unity, so the catalog can admit primes congruent to one modulo 32. The three selected fields give product 2,817,505,441 and centered capacity 1,408,752,720. The original admitted coarse addresses ranged over all 2,048 model features give the signed bounds below. Each endpoint uses the exact per-head gain range and unchanged F13 values and skip.

| Guarded integer | Minimum | Maximum |
| --- | ---: | ---: |
| F30 high | −1,022,956,373 | 636,668,083 |
| F46 fine | −596,248,767 | 555,071,673 |
| F30 high after skip | −1,376,143,664 | 1,369,229,491 |

The smallest centered CRT margin is 32,609,056. The conditional B217 simultaneous unit coefficient box at N=8,192 gives maximum decoder argument 31,735,920,993 at field 1,601. The additional native low skip contributes at most 31,219 under its coefficient and sampler bounds, leaving 7,648,096 whole phase units for later additive errors. This is an explicit allowance under the model. A protected producer still has to justify its realized input errors against the declared conditions. [Independent exact preflight](../../benchmarks/batch-221-split-residual-preflight.json) · [B217 unit box](217-small-field-occupancy.md)

The native runner reuses the B219 code for issuance, weighted tensor, three-component lowering, relinearization and encrypted skip. Actual RingT degrees are `[16,64,32]`. All 245,760 unsigned ambient words agree with the exact coefficient decoder. The observed high-basis, lower and relinearized checks include 294,912 component quotients, 12,288 selected phase pairs and 6,144 selected encrypted-skip phases. The highest selected decoder argument was 95,563,737. The local lowering and relin residual peaks were 50 and 6 raw phase units. Trusted release was by exact query-root evaluation and centered CRT on the existing encrypted field outputs. The candidate's encrypted successor is the direct native addition of a separately encrypted skip input. [Native replay](../../benchmarks/batch-221-split-residual-replay.json) · [Additive driver](../../experiments/quantized/stories_b221_split_residual_test.go)

| Prepared 32-query packet | B219 four fields, N=16,384 | B221 two panels, N=8,192 |
| --- | ---: | ---: |
| Actual serialized common relinearization key | 524,384 B | 262,240 B |
| Actual prepared QP wire | 8,393,952 B | 6,299,472 B |
| Actual additional encrypted skip wire | 1,049,848 B | 788,340 B |
| Actual factored output wire | 2,099,696 B | 1,576,680 B |
| High QP tensors and low relinearizations, each | 8 | 12 |
| Source-derived Q or P limb transforms | 104 | 156 |

The one B221 key is the same realized material across all six field/panel paths. Separate banks of identical geometry would serialize to 524,480 B per separate panel policy, 786,720 B per separate field policy, or 1,573,440 B if duplicated per field and panel. These duplicate-bank sizes are forecasts. The candidate retains the B219 smaller receiver's six low skip objects, 36 explicit component ModDowns, and 98,304 tensor coefficient positions per limb. The four-field control ran on its own two key draws and different physical dimension. The prepared comparison gives no latency or security ranking. [B219 measured wire geometry](219-small-field-receiver.md) · [B168 full projection reference](168-shared-weighted.md)

This closes the previous fixed three-field capacity obstruction for the tested prepared workload using a separate tuple. The remaining discriminator is a paid protected F40 gain producer feeding these same native receiver phases and an encrypted selective release that preserves both output channels. Trusted CRT, protected coefficient selection and repacking, nonlinear continuation, and actual joint key security have separate costs and correctness conditions. The F13 skip is an established linear consumer. [Confirmed four-field control](219-small-field-receiver.md) · [B216 selected coefficient](216-query-crt-head-fold.md)

## Reproduction

Freeze `68ed92c`, compiled source `38ce6fbef7cce017a4cde74944c9be876cf0b42e`. Executable SHA-256 `2e4366bb1575392f99e2c2e2de30bdfa82066e76b99b274bcade82cf5d93ad46`, native raw SHA-256 `d3cad441e720537061efafb80bde0b5450550bf94b3a01f9952090c4a3b19bbe`. Native Go 1.25.2 and Lattigo 6.2.0 ran once on Apple M1 Max macOS 27.2.1 arm64 under ordinary verification lease `9f6c24a0-3b1a-40fd-88ea-95c375eb3370`. The public input is the same B219 fixture and one native key draw used fresh entropy. Independent review rederived the guard and checked the exact field and CRT fingerprints and actual serialized material. [Native Go completion](../../benchmarks/batch-221-split-residual.log)

```sh
python3.12 -B -m experiments.b221_split_residual_preflight \
  | diff - benchmarks/batch-221-split-residual-preflight.json
python3.12 -B -m experiments.replay_b221_split_residual \
  | diff - benchmarks/batch-221-split-residual-replay.json

lab="$PWD"
scratch="$(mktemp -d)"
source="$(git rev-parse HEAD)"
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$scratch/input.json"
python3 tools/research_resources.py run --owner b221-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly -c -o "$scratch/quantized.test"
cd "$lab/experiments/quantized"
python3 "$lab/tools/research_resources.py" run --owner b221-verify --kind verification \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B221_SOURCE="$source" MOLLU_B221_FIXTURE="$scratch/input.json" \
  MOLLU_B221_PREFLIGHT="$lab/benchmarks/batch-221-split-residual-preflight.json" \
  MOLLU_B221_RECEIPT="$scratch/native.json" \
  "$scratch/quantized.test" -test.run '^TestBatch221SplitResidual$' -test.v -test.count=1
```
