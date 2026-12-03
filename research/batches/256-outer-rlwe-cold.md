# Batch 256 · The sparse outer descriptor qualifies for cold-plan timing

All six first transactions passed in the untimed pilot. Both BGV arms used B251's private encoder reuse and produced exact hidden values and scores on both 512-query cohorts. The specialized arm constructed the generic outer descriptor exactly once per invocation. Neither control constructed it. Packed standard CKKS passed its existing `0.25` gate. **The paired cold-plan timing decision remains pending an exclusive CPU window.** [Frozen protocol](256-outer-rlwe-cold-spec.md) · [Untimed raw observations](../../benchmarks/batch-256-outer-rlwe-cold-pilot-raw.json) · [Deterministic replay](../../benchmarks/batch-256-outer-rlwe-cold-pilot-replay.json)

| Arm | Passing first transactions | Maximum hidden error | Maximum packed complex error | Native wire |
|---|---:|---:|---:|---:|
| A, packed standard CKKS | 2/2 | `8.8795e-5` | `0.0188283` | 7,243,840 B |
| B, B251 reply reuse with stock BGV outer | 2/2 | 0 | 0 | 6,809,664 B |
| C, B251 reply reuse with B255 outer RLWE | 2/2 | 0 | 0 | 6,809,664 B |

The pilot traversed all 14 ordered B253 stage boundaries without reading a transaction clock. Every invocation issued its own request and decoded its own reply through the same fresh private client. The compiled overlays select the B255 outer constructor in C alone, and select the B251 reply path in both BGV arms. The observer binds both rendered files, the exact command, executable and clean source, and preserves the previous B253 mode. CPython 3.12 replayed the pilot and its retained binary. The targeted verification ran 33 Python tests, including synthetic B256 manifest and arm-accounting checks, and exactly replayed the prior eligible B253 campaign and B255 qualification. The native macOS ARM64 pilot used Go 1.25.2 and Lattigo 6.2.0 at `e7816c2ec71e1f597014f765ca89c98b9dcf984c`, with executable SHA-256 `5fd7347f56e8bbe984b53edc2b23a6b0fb1f80f22b83f376a4bb4f2effddbb94`. [Pilot log](../../benchmarks/batch-256-outer-rlwe-cold-pilot.log) · [B253 observer](253-cold-first-transaction.md) · [B255 native differential](255-sparse-outer-rlwe.md)

The decisive comparison measures whether the omitted outer-ring setup matters in the complete first transaction. The B255 ring counts and the prior B253 input-stage times identify the intervention and relevant stages. The frozen practical boundary is a median C/B ratio of at most 0.95 with a win in every paired block; C/A uses the same wall criteria plus lower wire. No native timing is included in the pilot.

## Reproduction

```sh
python3.12 -B -m experiments.replay_b256_outer_rlwe_cold \
  --pilot benchmarks/batch-256-outer-rlwe-cold-pilot-raw.json --verify-summary
python3.12 -B -m unittest experiments.test_b256_outer_rlwe_cold experiments.test_b253_cold_first_transaction \
  experiments.test_execution_provenance experiments.test_b239_classifier_transaction

export B256_PREPARED_DIR="$PWD/.check/b256-prepared"
python3.12 -B tools/research_resources.py run --owner mollu-b256-build --kind build \
  --cpu 2 --ram-mib 3000 --scratch-mib 96 --wait-seconds 45 -- \
  python3.12 -B -m experiments.observe_cpu_window prepare \
  --mode classifier-cold-outer-rlwe --output "$B256_PREPARED_DIR"

# Accuracy-only, using both rendered sources bound into the prepared executable.
export MOLLU_B256_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B256_OVERLAY_SOURCE="$B256_PREPARED_DIR/overlay/plan.go"
export MOLLU_B256_OVERLAY_DRIVER="$B256_PREPARED_DIR/overlay/driver.go"
export MOLLU_B256_PILOT_RECEIPT="$PWD/.check/b256-pilot-fresh.json"
python3.12 -B tools/research_resources.py run --owner mollu-b256-pilot --kind verification \
  --cpu 1 --ram-mib 2200 --scratch-mib 96 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    cd experiments/quantized
    "$B256_PREPARED_DIR/quantized.test" -test.run "^TestBatch256ColdOuterFirstTransaction$" -test.v -test.count=1
  '
python3.12 -B -m experiments.replay_b256_outer_rlwe_cold \
  --pilot "$MOLLU_B256_PILOT_RECEIPT" --binary "$B256_PREPARED_DIR/quantized.test"
```

Use the actual acknowledged Herdr hold path and absolute host deadline for `B256_COORDINATION_EVIDENCE` and `B256_COORDINATION_END_WALL_NS`. Build before the window and preserve the result directory of each started attempt.

```sh
B256_RESERVATION="$PWD/.check/b256-reservation.json"
B256_SERIES="$PWD/.check/b256-cold-series"
python3.12 -B tools/research_resources.py run --owner mollu-b256-cold --kind measurement \
  --cpu 1 --ram-mib 3000 --scratch-mib 160 --wait-seconds 20 --exclusive \
  --observer-reservation "$B256_RESERVATION" --window-seconds 45 \
  --coordination-evidence "$B256_COORDINATION_EVIDENCE" \
  --coordination-end-wall-ns "$B256_COORDINATION_END_WALL_NS" -- \
  python3.12 -B -m experiments.observe_cpu_window run --mode classifier-cold-outer-rlwe \
  --prepared "$B256_PREPARED_DIR/prepared.json" --reservation "$B256_RESERVATION" --attempt "$B256_SERIES"
```

Replay the recorded UUID directory with `python3.12 -B -m experiments.replay_b256_outer_rlwe_cold <bundle> --require-eligible`. The first eligible result closes the test under the frozen protocol.
