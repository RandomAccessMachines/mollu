# Batch 254 · Four feature keys preserve the encrypted energy gate

The four-key CKKS fold passed both fresh draws of the prepared 32-query Stories260K workload. It retains the same residual ciphertext and preserves the `5e-4` complex energy gates. Its maximum observed complex difference from the paired native six-key energy was `2.448431e-10`. Removing two compatible Q0 feature keys saves **524,512 B** of native seeded key objects and **1,048,576 B** of expanded coefficient arrays. The candidate performs two more feature switches and keeps six additions. Retain the qualified four-key subset for this output and key-object trade-off. [Frozen protocol](254-native-four-key-fold-spec.md) · [Native accuracy and key receipts](../../benchmarks/batch-254-native-four-key-fold-raw.json) · [Independent replay](../../benchmarks/batch-254-native-four-key-fold-replay.json)

## Shared encrypted state and gates

Both arms consume the same three actual B249 encrypted requests within each draw. All common keys come from the same realized B249 issuer. The compact evaluator uses only the four high-cap key objects and four native feature-key objects in the subset. It computes the actual head sum, residual, square and rescale. The two folds consume independent equal copies of that Q0 square ciphertext. The original pinned `b249Evaluate` also runs on the original encrypted request and full key bank. Its residual equals the shared candidate residual and its energy equals the direct fork's output bit for bit. The stock check supplies an independent native entry point for the unchanged control. All original encrypted request and expanded shared key digests remain unchanged. [Pinned B249 implementation](../../experiments/quantized/stories_b249_ckks_rms_energy_test.go) · [B254 driver](../../experiments/quantized/stories_b254_native_four_key_fold_test.go)

| Fresh draw | Shared residual complex model error | Direct energy complex model error | Compact energy complex model error | Maximum paired complex energy difference |
| --- | ---: | ---: | ---: | ---: |
| Pilot | `3.157961e-4` | `1.803592e-4` | `1.803592e-4` | `2.245091e-10` |
| Extra draw | `3.258531e-4` | `1.860404e-4` | `1.860405e-4` | `2.448431e-10` |

The maximum compact energy error against the exact prepared reference is `1.861497e-5`. The largest imaginary energy magnitude is `3.775119e-10` across the compact releases. Both arms pass the strict real chart gate `(-1,1)`. The degree-one batched standard NTT residual stays at level 1 and scale `2^51`. The degree-one batched standard NTT energy stays at level 0 and scale `7·2^102/q1`. Every decoded slot enters the original gate against both references. The replay independently recomputes the two clear references, checks scale enclosures and the full representation metadata, and computes the paired difference from all actual decoded words. [B249 reference and output scopes](249-ckks-rms-energy.md)

## Exact fold and realized operations

Lean's `support_card_le` formalizes the count bound behind the B252 frontier. Every offset in the abstract support uses a bounded count per available key. The proof takes the finite image of all count vectors and bounds its size by the product of their interval lengths. The concrete Lean reference checks that the selected composition's eight gates cover all 64 feature shifts. Connecting a real circuit to this support definition uses the B252 path model. The native comparison separately checks repeated switching, encrypted errors and metadata. [Frozen theorem](254-fold-support-lean-spec.md) · [Lean proof](../../Mollu/FoldSupport.lean) · [Concrete case](../../experiments/ReferenceFoldSupport.lean) · [Independent review](../reviews/batch-254-independent.md)

Each binary fold adds one shifted copy of the current state. In the compact variant the shifts 256 and 1,024 are implemented as two consecutive shifts by 128 and 512, respectively, before the corresponding addition. On ideal physical slots, `R_a R_a=R_(2a)` even before projecting onto the replicated logical indices. The integer replay checks every physical origin at each stage and an exact unique source for each of the 64 features at every output. The operation sequence implements the existing Hu et al. storage-efficient composition at B252's chosen subset. [B252 exact frontier](252-feature-fold-frontier.md) · [Hu et al., Algorithm 3](https://opencryptology.org/2023/1407/versions/20260428T172000Z.pdf#page=19)

The first three decoded step differences are zero in both draws. The first composed switch pair produces a maximum observed difference of `9.502565e-10` across the two draws at that raw fold stage. The last raw fold difference reaches `1.713898e-9` before the energy scale factor of seven. The actual composed and direct energy frames differ. If a native rotation equals its ideal slot action plus local error, the composed shift propagates the first local error through the second rotation and adds a second local error on the altered ciphertext. This observation supplies no independence assumption or uniform error bound. [Step and output receipts](../../benchmarks/batch-254-native-four-key-fold-replay.json)

| Actual key objects or charged operation | Direct | Four keys |
| --- | ---: | ---: |
| Q1 key objects kept | 4 | 4 |
| Q0 feature keys | 6 | 4 |
| Q0 feature-key accesses | 6 | 8 |
| Feature additions | 6 | 6 |
| Native seeded evaluation key bytes | 4,719,952 | 4,195,440 |
| Expanded key coefficient bytes | 9,437,184 | 8,388,608 |
| Projected both-state first native packet | 7,080,902 | 6,556,390 |
| Recurrent native request and both states | 2,360,950 | 2,360,950 |

Both draws attest the same two Q0 removals and native expanded coefficient reductions. The paired worker owns the full source bank as well as the subset references, so the object counts leave process RSS open. Likewise the charged complete first packet uses actual object lengths, without a separate transport or runtime measurement. The compact arm uses two extra unhoisted switches in the source model, or 14 additional limb transforms. The observed changes do not establish uniform precision or equivalent joint evaluation-key security. A later timing comparison should load each bank separately and keep the workload and both-state contract. [Pinned key-switch arithmetic](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go)

## Reproduce

Freeze `68ad5a5`, compiled source `bedb1002a74ad8c17ba8872f06fea4352d5358d9`. The raw SHA-256 is `56b058f63fd0aceed793d0fe0d56b73f7da840bcd43a00eb6378b83b0ed77aa4`. The binary SHA-256 is `360adea8a2d7efb54348d52ec9519c25afced65dd7535b61133a45c680507fd4`. Go 1.25.2 with Lattigo 6.2.0 executed on macOS ARM64 under one ordinary CPU lease `80af11cc-40dc-4cbe-8fc5-f0d6cb153b06`. A compile preflight caught an `int64` versus `int` size comparison before any native draw. The correction changes only that comparison. The pinned B249 files remain byte-identical. The local run executed the targeted correctness test and exact artifact replay. [Compile preflight](../../benchmarks/batch-254-native-four-key-fold-preflight.log) · [Native correctness log](../../benchmarks/batch-254-native-four-key-fold.log)

```sh
python3.12 -B -m experiments.replay_b254_native_four_key_fold --verify

export MOLLU_B254_ROOT="$PWD"
export MOLLU_B254_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B254_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b254-four-key --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 128 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B254_OUT/fixture.json"
    cd "$MOLLU_B254_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B254_OUT/quantized.test"
    MOLLU_B254_RECEIPT="$MOLLU_B254_OUT/native.json" MOLLU_B254_FIXTURE="$MOLLU_B254_OUT/fixture.json" \
      MOLLU_B254_B170="$MOLLU_B254_ROOT/benchmarks/batch-170-residual-rms-fixture.json" \
      "$MOLLU_B254_OUT/quantized.test" -test.run "^TestBatch254NativeFourKeyFold$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b254_native_four_key_fold \
  --raw "$MOLLU_B254_OUT/native.json" --binary "$MOLLU_B254_OUT/quantized.test"
```
