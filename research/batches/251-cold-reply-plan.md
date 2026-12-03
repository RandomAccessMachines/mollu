# Batch 251 · Reuse the BGV message encoder for reply decoding

The early BGV classifier can reuse its client's degree-512 message encoder for the level-zero packed reply. The candidate removes two degree-512 public parameter ring constructions and reduces each BGV client from two native encoder constructors to one. For two independent client keys, the original and revised plans returned byte-identical ciphertext replies and exact matching hidden ciphertexts, native score columns and rounded outputs. The paired plans had the same B242 material digest and the transaction remained **6,809,664 B**. B243's measured rankings apply to its original preloaded plans. Cold startup remains unmeasured for this change. [Frozen specification](251-cold-reply-plan-spec.md) · [Native receipt](../../benchmarks/batch-251-cold-reply-plan-raw.json) · [B243](243-fresh-client-transaction.md)

| Construction in the BGV reply path | Original B242 | Reuse |
|---|---:|---:|
| Degree-512 one-limb public Q ring | 1 | 1 |
| Degree-512 public T ring | 1 | 0 |
| Degree-512 public multiplication ring | 1 | 0 |
| Native encoder constructors per fresh client, including input | 2 | 1 |

The generic one-limb RLWE descriptor still builds its own Q₀ tables and supplies the same public digest. During release, the client's existing stock encoder uses its active Q₀ prefix and the already instantiated T ring. This avoids constructing a second BGV parameter object and its auxiliary multiplication ring. The output helper accepts the actual B236 coefficient-domain level-zero release with an ordinary representation and a unit modular scale. It retains an independent decoded-word buffer in each client. The encoder and its native pools are private to that client. The tests checked that releasing one client reply leaves the other client's buffer intact. The same hash-checked constructor seam uses the original standard CKKS path and reproduces its B242 digest. [Lattigo 6.2 BGV parameter construction](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go) · [Lattigo 6.2 BGV decode](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

## Exact phase and native transaction checks

On a canonical coefficient `a`, the native level-zero decoder forms `center_Q0(T·a mod Q0) mod T`, then applies the inverse modular scale and the batched T transform. The exact oracle evaluates that polynomial by Horner at the two rows of signed roots `ζ^(±5^j)`. It checks all 512 slots at scale 1 and the actual final scale 118,303, with zero, wrapped and both signed-midpoint sides among the exercised phases. Both native decoders agree. The Q₀ and T root constants agree, including both complete NTT tables, and the narrow decoder rejects seven unsupported examples. These checks cover the tested active-prefix contract. [Exact replay](../../benchmarks/batch-251-cold-reply-plan-replay.json) · [Existing centered decoding statement](../../Mollu/BGVDecode.lean)

Each of the two original clients issued one native request on its pinned confirmation cohort. Within that client, both arms consumed the same 6,553,632 B request. Their degree-four reply frames each contained the same 256,032 B. The client opened replies in reverse order across the two independently keyed contexts. All 10,240 scores matched before rounding, and both hidden and release gates had zero error. Both original encrypted requests were evaluated again after release, with exact reply and hidden equality. The program also compares the original and candidate request and reply headers and preserves both public digests across the run. The reused encoder performs both candidate reply decoding and the hidden diagnostic decode. A full revised issuance-to-release lifecycle is a separate gate for the cold experiment. [Independent review](../reviews/batch-251-independent.md)

## Verification and next discriminator

The first compilation caught an array-versus-slice comparison in the test assertion before key generation. The corrected test compares the original fixed-size headers directly. The source `f0c473b997d2ca1694ebcd883634b8fcfe2574dc` passed the B242 client binding test and the B251 native differential on macOS ARM64 with Go 1.25.2 and Lattigo 6.2.0 under an ordinary CPU lease. CPython 3.12 checked the exact oracle, compiled source overlay and retained executable. [Compile preflight](../../benchmarks/batch-251-cold-reply-plan-preflight.log) · [Native verification](../../benchmarks/batch-251-cold-reply-plan.log)

B243's fixed-order public preparation observations differ by 12.489 ms. The eliminated work is a concrete contributor candidate, and its share of that difference remains open. A bounded cold experiment would use six matched blocks covering all six orders of original BGV, revised BGV and packed standard CKKS. Each arm would use a fresh process, one public plan and one first transaction on the same assigned cohort, with all three timed under the same reserved conditions. Separate public artifact parsing, ring setup, sparse projection, model/weight preparation, frame factors, fresh client setup and the complete transaction. Retain the full process total and both output gates. The charged generic Q₀ constructor belongs in the public span and the revised decoder guard belongs in release.

```sh
python3.12 -B -m experiments.replay_b251_cold_reply_plan --verify

export MOLLU_B251_ROOT="$PWD"
export MOLLU_B251_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B251_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b251-cold-reply --kind verification \
  --cpu 1 --ram-mib 2200 --scratch-mib 96 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    python3.12 -B -m experiments.b251_reply_overlay "$MOLLU_B251_OUT/overlay"
    cd "$MOLLU_B251_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -overlay "$MOLLU_B251_OUT/overlay/overlay.json" -c -o "$MOLLU_B251_OUT/quantized.test"
    MOLLU_B251_RECEIPT="$MOLLU_B251_OUT/native.json" MOLLU_B251_OVERLAY_SOURCE="$MOLLU_B251_OUT/overlay/plan.go" \
      "$MOLLU_B251_OUT/quantized.test" -test.run "^TestBatch(242ClientCodecBinding|251ColdReplyPlan)$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b251_cold_reply_plan \
  --raw "$MOLLU_B251_OUT/native.json" --binary "$MOLLU_B251_OUT/quantized.test"
```
