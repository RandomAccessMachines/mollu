# Batch 255 · The sparse classifier needs only an outer RLWE descriptor

The early BGV classifier passed with native generic RLWE parameters for its degree-4,096 outer ring and the original stock BGV parameters for its degree-512 message ring. Both tested clients issued requests through the specialized plan and recovered all 10,240 scores exactly. The same requests gave identical hidden ciphertexts and packed reply bytes with the stock outer descriptor. The plan digest and **6,809,664 B** wire contract matched B251. The specialization omits the full-degree plaintext ring and the full-degree two-limb multiplication ring. [Frozen protocol](255-sparse-outer-rlwe-spec.md) · [Native receipt](../../benchmarks/batch-255-sparse-outer-rlwe-raw.json) · [Exact replay](../../benchmarks/batch-255-sparse-outer-rlwe-replay.json) · [Independent review](../reviews/batch-255-independent.md)

| Degree-4,096 outer constructor | Stock BGV with B251 | Specialized RLWE with B251 |
|---|---:|---:|
| Q subrings | 3 | 3 |
| T subrings | 1 | 0 |
| Auxiliary multiplication subrings | 2 | 0 |

Both variants retain their stock small-message rings, sparse projection and one-client B251 codec. The generic outer constructor derives the native BGV literal and validates the standard NTT representation, scale one modulo T and empty P. Primality of `T=147457` and `2N | T−1` give a full split in the outer ring. The adapter calls the native Q constructor and checks coprimality with T on every limb. The rejected parameters cover non-splitting and composite T, a common prime, T above Q₀, a different degree, and a nonempty auxiliary basis. The full-degree T tables and multiplication ring served the stock parameter constructor. The evaluator's sparse encoder, checker and two-layer keyless tensor instead consume the degree-512 message transform and the explicit Q arithmetic. [Pinned BGV constructor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go) · [Pinned RLWE parameters](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/params.go)

The differential compares all corresponding outer and message Q root tables, the small T root tables, sparse projection coordinates, inverse-T scalars and frame headers. For every active Q prefix and modular scales 1 and 17,931, an independent path takes the stock degree-512 plaintext coefficients, selects their centered T representatives, applies `T⁻¹ mod q_i`, embeds at stride eight and transforms the full ring. Across six transparent evaluations, all 49,152 native limb coefficients and 3,072 decoded slots matched. The two native clients used separate private scratch and released replies in reverse order. In the inherited observation schema, `repeat_reply_sha256` records the same-request original descriptor's reply for the byte comparison.

The result establishes a narrower constructor for this specific sparse classifier. B253's 12.716 ms median input-parameter stage combines the work changed here with the remaining Q, small message, projection and inverse-T setup. The number of omitted subrings does not price their elapsed time. The next decisive comparison can place this constructor beside B251 and the same standard CKKS arm in a fresh reserved, balanced cold-plan campaign. Keep the actual complete-transaction target and stage accounting. The wire and cryptographic parameters stay equal in the two BGV implementations, with comparative security against CKKS and whole-process memory remaining separate. [B253 measured boundary](253-cold-first-transaction.md)

## Reproduction

The local verification used Go 1.25.2, Lattigo 6.2.0 and macOS ARM64 under a cooperative one-CPU lease. Compiled source `6ffb9b5d08c99b097993219abdf9cabc386003ac`, executable SHA-256 `690073b48f42a248dd327187b308af30082b602d3d3f9229434c34cbbfcc4f4f`, and rendered overlay SHA-256 `3328be24abbcfeb1ac4081bcf1a2afdeb6376a2119a85b1408ec9adb24fc96db`. CPython 3.12 replayed the exact parameter, constructor and transaction evidence. The archive is accuracy-only. [Native log](../../benchmarks/batch-255-sparse-outer-rlwe.log)

```sh
python3.12 -B -m experiments.replay_b255_sparse_outer_rlwe --verify

export MOLLU_B255_ROOT="$PWD"
export MOLLU_B255_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B255_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b255-sparse-outer --kind verification \
  --cpu 1 --ram-mib 2500 --scratch-mib 96 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    python3.12 -B -m experiments.b255_outer_overlay "$MOLLU_B255_OUT/overlay"
    cd "$MOLLU_B255_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -overlay "$MOLLU_B255_OUT/overlay/overlay.json" -c -o "$MOLLU_B255_OUT/quantized.test"
    MOLLU_B255_OVERLAY_SOURCE="$MOLLU_B255_OUT/overlay/plan.go" MOLLU_B255_RECEIPT="$MOLLU_B255_OUT/native.json" \
      "$MOLLU_B255_OUT/quantized.test" -test.run "^TestBatch255SparseOuterRLWE$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b255_sparse_outer_rlwe \
  --raw "$MOLLU_B255_OUT/native.json" --binary "$MOLLU_B255_OUT/quantized.test"
```
