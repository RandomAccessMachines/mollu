# Batch 247 · Direct CKKS control for the prepared Stories residual

One keyless standard CKKS multiplication and one addition passed the `5e-4` real residual gate in both fresh draws on the 32 pinned Stories260K pairs. The native transaction took **1,180,936 B**, 85.94% below B246's first prepared transaction and 85.01% below its recurrent transaction. This comparison applies to a trusted client that may receive four complex head-pair values per feature and release their real sum. B246 preserves exact signed residual fragments. The distinct release requirements determine which comparison applies. [Frozen protocol](247-direct-prepared-ckks-spec.md) · [B246 parity reply](246-native-stories-parity.md)

| Native frame traffic | B246 parity reply | B247 direct CKKS |
|---|---:|---:|
| Prepared ciphertext request | 7,087,812 B | 787,386 B |
| Reply | 788,340 B | 393,550 B |
| Public and evaluation keys transmitted | 524,496 B | 0 B |
| First transaction | 8,400,648 B | 1,180,936 B |
| Recurrent transaction, retaining installed keys | 7,876,152 B | 1,180,936 B |

The CKKS request independently encrypts gain, difference and the client-merged mean plus skip. Each degree-one frame is 262,462 B in the native format. The native degree-two reply includes all three polynomial components. If independently issued mean and skip are required, one extra frame of this geometry raises the byte model to 1,443,398 B. That mode would also need one extra addition and a separate numerical check. All measured sizes are native serialized bytes, with no application framing or network timing. [Native receipts](../../benchmarks/batch-247-direct-prepared-ckks-raw.json) · [Independent arithmetic replay](../../benchmarks/batch-247-direct-prepared-ckks-replay.json)

## Packed identity and accuracy

Write the prepared gains as `g = (2^16 J_high + J_fine) / 2^33` and differences as `d = D / 2^13`. For four pairs of heads with indices `h` and `h+4`, the real part of `(g_h + i g_{h+4})(d_h − i d_{h+4})` gives both diagonal head products. The independent exact oracle sums the eight products directly and checks that the paired sums plus the dyadic offset give every original F46 residual word. The CKKS client uses a standard ring of degree 16,384 with 8,192 occupied slots, one prime `36028797017456641`, and ordinary scales `2^25`, `2^25` and `2^50` for the request. The single product has the same scale as the offset. The exact maximum of `|Re|+|Im|` on the ideal packed result is about 1.299, which bounds each normalized canonical coefficient by the inverse-transform triangle inequality. The centered output radius in those units is approximately 16. This bound concerns the clear curve. [CKKS canonical embedding](https://eprint.iacr.org/2016/421)

| Draw | Maximum real model error | Maximum real error from exact prepared result | Maximum complex packed curve error |
|---|---:|---:|---:|
| 0 | `3.1045681e-4` | `4.5110935e-5` | `2.5708160e-5` |
| 1 | `2.9536972e-4` | `3.5805024e-5` | `2.3820630e-5` |

The exact prepared result has maximum real model error about `3.0550788e-4` before CKKS. These two draws use default independent ternary CKKS secrets and fresh encryption randomness. Every native frame was decoded back to bit-identical bytes and checked for the prescribed metadata. The replay reconstructs all 2,048 clear values and rechecks each retained numerical release. The complex packed maxima are native diagnostics computed on the 8,192 slots. A trusted decryptor receives that full complex vector, which includes real head-pair partials and the imaginary cross terms. B246's documented selective release reconstructs signed CRT fragments from chosen coefficient locations. The exercise does not prove selective disclosure for either underlying ciphertext. [Numerical evidence](../../benchmarks/batch-247-direct-prepared-ckks-replay.json)

## Decision and verification

B247 is the stronger byte control when the owner can issue the three prepared CKKS frames and the receiver can decrypt partials and sum them. The ordinary masked-secret handling, circuit and published evaluation keys differ from B246, so the first-request byte difference supplies neither a security equivalence nor a runtime ranking. The un-relinearized level-zero reply serves the trusted terminal contract. A useful next discriminator would price an evaluator-side head sum and selected encrypted release, including the Galois keys, relinearization, any mask and its scale, and verify it at the same residual boundary before extending to the next model layer. The paired readout uses standard complex arithmetic.

Go 1.25.2 and Lattigo 6.2.0 compiled and ran on macOS ARM64 under one cooperative CPU lease at source `49e0db821ac6f4a0945ee3b614cfe1eed74207ed`. The retained executable SHA-256 was `9b69f3d5340f946097fb35277cbb46744f795cf4a4c78a470b36fd61bf00f630`. CPython 3.12 replayed the public fixture, exact paired identity, native result bytes and all final numerical gates. The preserved run is accuracy-only. [Execution log](../../benchmarks/batch-247-direct-prepared-ckks.log)

```sh
python3.12 -B -m experiments.replay_b247_direct_prepared_ckks --verify --require-admission

export MOLLU_B247_ROOT="$PWD"
export MOLLU_B247_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B247_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b247-ckks --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 96 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B247_OUT/fixture.json"
    cd "$MOLLU_B247_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B247_OUT/quantized.test"
    MOLLU_B247_FIXTURE="$MOLLU_B247_OUT/fixture.json" MOLLU_B247_RECEIPT="$MOLLU_B247_OUT/native.json" \
      "$MOLLU_B247_OUT/quantized.test" -test.run "^TestBatch247DirectPreparedCKKS$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b247_direct_prepared_ckks \
  --raw "$MOLLU_B247_OUT/native.json" --binary "$MOLLU_B247_OUT/quantized.test" --require-admission
```
