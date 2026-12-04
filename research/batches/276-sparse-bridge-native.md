# Batch 276 · H32 encapsulation brings both native RMS layouts into the carry domain

The frozen H32 stage scout passes on the first paired draw. Both actual B271 coefficient packets reach native sparse CoeffsToSlots with all 32 retained carries in `[-3,3]` and maximum complex error below `3.79e-9` in q0 units. This resolves the observed dense carry-domain failure at the ingress boundary. The bridge adds 917,840 B of native seeded key material to that path. No functional polynomial or normalized residual computation was executed. [Frozen protocol](276-sparse-bridge-native-spec.md) · [Native raw phase and key receipt](../../benchmarks/batch-276-sparse-bridge-raw.json.gz) · [Exact replay](../../benchmarks/batch-276-sparse-bridge-replay.json)

## Native stage boundaries

Both arms use one common dense producer secret and an independently sampled weight-32 ternary secret, with 21 positive coefficients in this draw. B and C retain the same paid high-precision factor path, q2 drop, diagonal map and Q0 chart as B271. Their original model residual errors are `3.0366967e-4` and `3.0591451e-4`, and their coefficient energy errors are `1.9104065e-4` and `1.9126340e-4`. Exact wire reads bind the resulting Q0 energies to the bridge test. No fresh encryption follows their generation.

The low test independently applies the actual Q0 dense-to-sparse key to a copy of each admitted energy. Its trusted sparse phase agrees with the original dense phase up to the measured bridge error. The ideal lift of those same Q0 components uses the backend's asymmetric midpoint rules. Across all 8,192 coefficients per arm, it obeys the magnitude premise and integral congruence of the positive-weight theorem. That theorem applies to the ideal lift before the return. The observed supported range is a stronger sample-specific description. [Lean midpoint theorem and scope](276-sparse-midpoint.md) · [Independent theorem review](../reviews/batch-276-independent.md)

Native ModUp uses the same two bridge objects. The separate untraced fork invokes the true Q2 sparse-to-dense return without a Trace and decrypts under the original dense secret. The primary path retains normalized Trace and provides the actual encrypted input to native CtS. Comparing the project of the untraced phase with the actual traced phase measures the additional Trace error. The replay checks every raw coefficient in both diagnostics and both CtS halves across all 128 physical repeats.

| Layout | Q0 bridge error / q0 | Q2 return error / q0 | Additional Trace error / q0 | CtS max error versus ideal lift / q0 | Supported carries |
| --- | ---: | ---: | ---: | ---: | --- |
| B, paired shards | `3.577694e-14` | `6.053491e-14` | `3.200135e-12` | `3.465459e-9` | −3 to 3 |
| C, shared-head two-cut | `3.838596e-14` | `5.842549e-14` | `2.902151e-12` | `3.782352e-9` | −3 to 3 |

## Key and continuation scope

The realized compressed bridge objects are 131,168 B for `dense→sparse` at Q0/P0 and 786,672 B for `sparse→dense` at Q2/P0. They expand to 1,835,008 B of coefficients. The 19-object producer union and 12 additional raised Galois keys retain their B274 geometry. All issued keys together account for 18,094,672 B native seeded payload. The two directed exposures form a dense/sparse cycle. Neither B274's observations nor the ideal integer theorem address concrete sparse-target exposure or the joint evaluation-key transcript. [Sparse-secret encapsulation prior art](https://eprint.iacr.org/2022/024)

The capped CtS still exits at Q1, scale `2^52`, with four-bit metadata even though the trusted full view recovers both halves. Further polynomial evaluation needs an explicit 32-slot and coordinate contract, and a separately priced legal basis with enough remaining levels. Carry qualification alone does not establish the B272 polynomial's actual encrypted error, the final RMS product, or runtime and security against stock continuation. Keep the H32 path as a qualified stage configuration only. [B274 dense counterexample](274-sparse-raised-phase.md) · [B272 scalar contract](272-fused-inverse-spec.md)

## Reproduction

Compiled source `644a6c29f7873c1c2d2a3620c6f3e9f5176c709a`; Go 1.25.2 and Lattigo v6.2.0 on macOS ARM64 under one cooperative CPU reservation `d625f48f-5082-4fc6-ad89-b7b1ba6dd76b`. The compressed file retains the exact original receipt bytes with uncompressed SHA-256 `091b286c0752d02bad6559a0a5a3213abe03beae24451a6a50704d6f98d754e7`. Python 3.12.12 replays all recorded arrays and serialized object charges. No separate timing window was used. [Native log](../../benchmarks/batch-276-sparse-bridge.log)

```sh
python3.12 -B -m experiments.replay_b276_sparse_bridge \
  | diff - benchmarks/batch-276-sparse-bridge-replay.json

# Use a clean checkout of the compiled source and a fresh receipt path.
out=$(mktemp -d "$PWD/.check/b276.XXXXXXXX")
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$out/fixture.json"
source_rev=$(git rev-parse HEAD)
python3.12 -B tools/research_resources.py run --owner mollu-b276-sparse-bridge --kind verification \
  --cpu 1 --ram-mib 2700 --scratch-mib 220 --wait-seconds 30 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B276_SOURCE="$source_rev" \
  MOLLU_B276_RECEIPT="$out/native.json" MOLLU_B276_FIXTURE="$out/fixture.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v -run '^TestBatch276SparseBridge$'
```
