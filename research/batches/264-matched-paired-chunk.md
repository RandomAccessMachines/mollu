# Batch 264 · Matched shards and a compact DuetFHE control

The shard contraction passed both frozen complex gates against a stronger matched CKKS control. At N8,192 both arms use the same realized one-P key bank and transport five input and two result objects. Their compact round trips tie at 1,706,258 B recurrent and 4,066,914 B on first use. The shard path uses one fewer relinearization and four fewer high-level Galois operations than the two-cut control. Both already share the energy product, rescale, and low-level feature fold. If each used its own minimal compatible bank, the observed dependency closure would give the shard path a 393,392 B smaller first packet. The experiment qualifies the operators and object ledger. It supplies no measured latency, separately loaded bank residency, or full inference result. [Original freeze](264-matched-paired-chunk-spec.md) · [Stronger control frozen before collection](264-matched-paired-chunk-revision.md) · [Native raw](../../benchmarks/batch-264-paired-chunk-raw.json) · [Replay](../../benchmarks/batch-264-paired-chunk-replay.json)

| Compact endpoint | Two-cut DuetFHE control | Shards |
| --- | ---: | ---: |
| Actual Q1 relinearization accesses | 3 | 2 |
| Actual Q1 head rotations and conjugations | 4 + 2 | 1 + 1 |
| Actual Q0 Galois operations | 8 | 8 |
| Native request bytes | 1,312,390 | 1,312,390 |
| Native two-state reply bytes | 393,868 | 393,868 |
| Shared seeded union bytes | 2,360,656 | 2,360,656 |
| Shared expanded key coefficient bytes | 4,718,592 | 4,718,592 |
| Active keys | 8 | 7 |
| Computed minimum active-bank first packet bytes | 3,804,546 | 3,411,154 |
| Active expanded key coefficient bytes | 4,194,304 | 3,407,872 |

The exact control uses `oA+i oB` and its product by `-i` before the two existing real projections. It applies the public NTT/Montgomery monomial `X^(3N/4)` to both polynomial components of the second real residual. Its two operands add and subtract that result from the first real residual. Their one product gives the two energies in the real and imaginary channels. This is the real-input convention of DuetFHE's dual-lane square, translated from `X^(N/4)` on the already imaginary lane. The native encoder decoded the square of the monomial as `-i` at all 4,096 slots with zero reported error. The NTT-domain multiplication agreed exactly with the signed coefficient shift on the tested error-bearing ciphertext components and both Q limbs. The public monomial preparation has one 131,072 B coefficient table and two limb NTTs plus two Montgomery passes. Its online application, two Gaussian-integer operations, and general rather than same-operand tensor product belong in a compact endpoint cost comparison. [DuetFHE v2, §III-A Eq. 2](https://arxiv.org/html/2611.29350v2#S3.SS1) · [Pinned CKKS tensor paths](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L786-L829)

The full sampled output gates cover two fresh independent key draws, two layouts and every physical slot of both encrypted replies. Shard residual and energy errors against the B170 model were at most `3.132003e-4` and `1.847801e-4`. The corresponding two-channel control errors were `3.184096e-4` and `1.895306e-4`. Observed respective maximum complex errors against exact prepared references were `2.647366e-5` and `1.692129e-5` for shards, and `2.480180e-5` and `1.540183e-5` for the compact control. Both retain degree one, Q1 scale `2^51` for the residual, and Q0 scale `7·2^102/q1` for the normalized energy. Both packed energy channels satisfy the chart. The independent replay recomputes the written error summaries from binary complex words and exact clear references. The QP primes, dense iid ternary sampler, RNS caps and emitted key material are identical within each paired draw. The ciphertext encryptions and the layout-specific plaintexts differ. This controls the banks and ordinary exposure while leaving the joint cryptographic argument and uniform degree/precision bounds open.

The shard state is organized as one ready real 32-query residual and energy. The compact control uses two 16-query channels. The separate ready-real diagnostic computes and qualifies four control states from the same residuals, at a native recurrent packet of 2,100,126 B. Compact readout instead ships one two-channel state at each level. A following real-only encrypted operator needs the separate states or an explicit conversion with cap and scale accounting. DuetFHE's lane-aware nonlinear path is a separate continuation. A same-endpoint timing test should also qualify the independently proposed compact control that shares its head fold by prospectively lowering one input scaling bit to preserve final scales. The present high-level access counts apply to the frozen B264 schedules. [DuetFHE v2, §III-B](https://arxiv.org/html/2611.29350v2#S3.SS2)

## Reproduce

Original freeze `017243c71d99cfe8a970a84760f912484318cbdd`. Stronger control freeze `3aee7c8ebbd9c7975827142adcff5f4a8909bcf6`. Compiled source `169248c9663a80fa159562afe8d4c29207de04bd` with executable SHA-256 `ca73499dc20e60e9529318c57e0a95edec9df75662664fd65b80eadd801d58ae`. The run used Go `1.25.2`, Lattigo `v6.2.0`, macOS ARM64 and ordinary CPU lease `d49fdbbc-fe3f-47bb-9461-d271017ec5a5`. [Native log](../../benchmarks/batch-264-paired-chunk-native.log)

```sh
python3.12 -B -m experiments.replay_b264_paired_chunk benchmarks/batch-264-paired-chunk-raw.json

export MOLLU_B264_ROOT="$PWD"
export MOLLU_B264_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B264_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b264-paired-chunk --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 128 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B264_OUT/fixture.json"
    export MOLLU_B264_FIXTURE="$MOLLU_B264_OUT/fixture.json"
    export MOLLU_B264_B170="$MOLLU_B264_ROOT/benchmarks/batch-170-residual-rms-fixture.json"
    cd "$MOLLU_B264_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B264_OUT/quantized.test"
    export MOLLU_B264_RECEIPT="$MOLLU_B264_OUT/matched.json"
    "$MOLLU_B264_OUT/quantized.test" -test.run '^TestBatch264PairedChunkControl$' -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b264_paired_chunk "$MOLLU_B264_OUT/matched.json" \
  --binary "$MOLLU_B264_OUT/quantized.test"
```
