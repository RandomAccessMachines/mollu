# Batch 270 · The low-scale producer fails before the coefficient map

Reject the frozen zero-added-prime `s=41,w=19` route for both B265 layouts on the first fresh paired key draw. The five original prepared operands were encoded at the prescribed lower scales, symmetrically encrypted under a common fresh secret, and serialized and reloaded. Integer scale-up restored the actual Q1 residual metadata to `2^51`. Both arms exceeded the original `5e-4` complex gate against the exact prepared reference before squaring or applying the low diagonal map. [Frozen protocol](270-low-diagonal-rms-spec.md)

| Arm | Max prepared error | Max model error | Prepared failures of 4,096 | Model failures of 4,096 |
| --- | ---: | ---: | ---: | ---: |
| B, paired shards | `7.4963312e-4` | `8.6129557e-4` | 52 | 76 |
| C, shared-head two-cut | `8.7434181e-4` | `1.0636759e-3` | 208 | 308 |

The first failed slots were 35 and 10. The lower-scale producer includes encoding, symmetric encryption and the native head operations; the scout does not decompose those error sources. Each arm used 1,312,390 B of requests and a 262,478 B residual reply. The common producer bank was 2,360,656 B compressed and 4,718,592 B expanded coefficient payload. No added diagonal keys were issued. The chart, off-support and ratio-eight branches were skipped at the frozen first gate. No bootstrap keys or second draw were generated. The Go command passed as a diagnostic and the recorded candidate acceptance is false. [Native receipt](../../benchmarks/batch-270-low-diagonal-rms-raw.json) · [Exact complex replay](../../benchmarks/batch-270-low-diagonal-rms-replay.json)

This is a native rejection of the charged no-extra-level ingress. B269's geometry and conditional diagonal bound still apply to their ideal inputs. A separately priced experiment can preserve the original factor precisions by paying one new upper Q limb for selective scale reduction on the energy branch. The extra modulus, high key rows and request bytes belong in that comparison. [B269 exact result](269-periodic-rms.md)

## Reproduction

The native probe used compiled source `5d684ca6c8a904c40d70240b9c050fd3397e9f5c`, Darwin ARM64, Go 1.25.2, Lattigo v6.2.0, one cooperative CPU under lease `87a7775c-d1d0-467a-86d1-865e931b3256`, and the exact B219/B170 fixture digests in the receipt. Each arm's 4,096 complex outputs replayed with exact squared rational gates through Python 3.12.12. [Native log](../../benchmarks/batch-270-low-diagonal-rms.log)

```sh
python3.12 -B -m experiments.replay_b270_low_diagonal \
  | diff - benchmarks/batch-270-low-diagonal-rms-replay.json

# Run from a clean checkout of the compiled source with a fresh receipt path.
out=$(mktemp -d "$PWD/.check/b270.XXXXXXXX")
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$out/fixture.json"
source_rev=$(git rev-parse HEAD)
python3.12 -B tools/research_resources.py run --owner mollu-b270-low-diagonal --kind verification \
  --cpu 1 --ram-mib 2200 --scratch-mib 128 --wait-seconds 30 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B270_SOURCE="$source_rev" \
  MOLLU_B270_RECEIPT="$out/native.json" MOLLU_B270_FIXTURE="$out/fixture.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v -run '^TestBatch270LowDiagonalRMS$'
```
