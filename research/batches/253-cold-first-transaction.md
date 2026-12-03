# Batch 253 · BGV reply reuse reduces cold-plan time and misses the frozen target

Reusing the BGV reply encoder lowered the paired median wall time by **4.145%** against the original early BGV plan. It won **11 of 12 blocks**, missing both parts of the frozen target of at least 5% and a win in every block. With fresh public construction charged, revised BGV was **8.12% slower** than packed standard CKKS in the paired median and won one block. Both BGV arms used **434,176 fewer bytes** per transaction, a 5.99% wire saving. The first attempt was eligible and closed the comparison. [Frozen protocol](253-cold-first-transaction-spec.md) · [Bound raw and summary](../../benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf) · [Independent review](../reviews/batch-253-independent.md)

| Newly built plan and fresh client | Median wall per request | Median process CPU per request | Median allocated bytes | GC cycles across 24 requests | Request and reply bytes |
|---|---:|---:|---:|---:|---:|
| A, packed standard CKKS | 51.995 ms | 51.989 ms | 47,674,176 | 84 | 7,243,840 |
| B, original early BGV | 57.929 ms | 58.026 ms | 54,937,652 | 117 | 6,809,664 |
| C, early BGV with B251 reuse | 56.056 ms | 56.009 ms | 53,628,744 | 115 | 6,809,664 |

Each block pairs the sum of two first transactions per arm. All 72 invocations built full new public plans and fresh clients and used distinct encrypted requests. Quartiles below are descriptive across the 12 paired blocks. CPU ratios use process CPU for the same spans. Allocation measures cumulative allocated bytes, separately from wall time, CPU time and GC counts. [Paired raw samples](../../benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf/campaign.json)

| Contrast | Median wall ratio | Wall IQR | Wall range | Median paired wall delta | Median paired CPU ratio | Faster blocks |
|---|---:|---:|---:|---:|---:|---:|
| C/B | 0.958554 | 0.951776–0.981469 | 0.926909–1.025645 | −4.804 ms | 0.959428 | 11/12 |
| C/A | 1.081154 | 1.054940–1.098450 | 0.982080–1.113075 | +8.333 ms | 1.081491 | 1/12 |
| B/A | 1.131361 | 1.092402–1.135581 | 1.000189–1.143237 | +13.529 ms | 1.131935 | 0/12 |

C/B was 0.955216 with B first and 0.964256 with C first. C/A was 1.070084 with A first and 1.089072 with C first. The twelve-block schedule rotated every arm through the three positions. The higher C/B block was block 10 under `CBA`, with the paired wall ratio 1.025645. Every transaction passed. The maximum CKKS hidden, real score and packed complex errors were `8.53705e-5`, `0.0231863` and `0.0241030`. Both BGV arms gave exact values before rounding. [Order-stratified replay](../../benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf/summary.json)

## Attribution and decision

| Median per-request stage | A | B | C |
|---|---:|---:|---:|
| Input parameters and sparse projection | 1.596 ms | 12.585 ms | 12.716 ms |
| Joint-basis parse and validation | 0.0001 ms | 0.194 ms | 0.184 ms |
| Weighted layers and transport preparation | 0.329 ms | 0.340 ms | 0.356 ms |
| Reply layout preparation | 0.879 ms | 2.425 ms | 0.914 ms |
| Complete public setup | 2.972 ms | 15.623 ms | 14.301 ms |
| Fresh private client setup | 0.246 ms | 0.222 ms | 0.220 ms |
| Encode and encrypt | 20.806 ms | 17.932 ms | 17.613 ms |
| First encrypted layer | 13.516 ms | 10.133 ms | 10.120 ms |

The median paired C−B reply-layout delta is −3.175 ms for two requests, while the full public setup delta is −3.130 ms. That locates the reduction in the planned reply work. The input-parameter delta is +0.039 ms in the same paired analysis. For C versus A the input-parameter stage alone differs by +21.383 ms per block at the paired median, alongside savings of 6.372 ms in encode and 6.857 ms in the first layer. The 12.716 ms input stage in C includes the outer and small-message parameter constructors, sparse projection roots and inverse-T setup. Their individual times remain unmeasured. The BGV-only public basis bytes were cached before timing and parsed again inside each BGV plan. [Stage receipts](../../benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf/summary.json) · [Plan constructor](../../experiments/quantized/two_stage_b242_fresh_client_test.go)

Keep B251 reuse as an exact implementation option with a modest measured cold-plan benefit. The current revision misses the practical promotion threshold and leaves standard CKKS quicker for this first-request boundary. B243's advantage for early BGV applies to its loaded-plan boundary. Security normalization and peak residency remain open. The next discriminator is a separate bitwise test of a generic outer RLWE descriptor with the existing explicit split and modular-scale checks, retaining the native small-message encoder and projection. That test targets the unused full-degree multiplication and plaintext rings inside the input stage. The measured stage total provides a place to investigate, with no individual savings estimate. [B243 loaded-plan comparison](243-fresh-client-transaction.md) · [B251 ownership and correspondence](251-cold-reply-plan.md)

## Observation and accuracy pilot

The observer covered 4.960 s from launch to exit on macOS ARM64 with Go 1.25.2. It recorded five process snapshots, no sampled competitor, and a maximum gap of 2.103 s. The coordinator receipt includes the Mollu and Prune hold and associated builds, calibration, security estimation, Lean and verification. The observer bound all 72 samples to the exact clean source `cc36a33eeaea8e62a6ebaa06da4f5799b13e83c7`, the prepared overlay, executable SHA-256 `9ac2cec5165d085a66432ceac77e493b4c905e0efae3dc6e9224bb0209e01529`, process and completed raw bytes. The raw campaign SHA-256 is `37f54a39fa7d41fb8e366f028c3e67e15fac6af97c7a208745b72eb23a11326d`. Sampled process checks supplement the cooperative reservation. One running process rebuilt public plans after common cached model data was available. [Expected execution](../../benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf/expected.json) · [Observer](../../benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf/observer.json) · [Coordination](../../benchmarks/batch-253-cold-first-transaction/prune-hold.json)

Before the observer launch, the three-arm accuracy pilot built a fresh public plan and private client for both confirmation cohorts. Both BGV arms gave exact hidden and final values. The B251 client issued each request with the same private encoder it later used for release. Standard CKKS passed the same gates with maximum packed complex error `0.0145702`, below `0.25`. [Qualification receipt](../../benchmarks/batch-253-cold-first-transaction-pilot-raw.json) · [Executable replay](../../benchmarks/batch-253-cold-first-transaction-pilot-replay.json)

| Pilot arm | Passing requests | Wire per request and reply | Maximum hidden error | Maximum packed complex score error |
|---|---:|---:|---:|---:|
| A, packed standard CKKS | 2/2 | 7,243,840 B | `6.7382e-5` | `0.0145702` |
| B, early BGV with original reply setup | 2/2 | 6,809,664 B | 0 | 0 |
| C, early BGV with B251 reuse | 2/2 | 6,809,664 B | 0 | 0 |

All six requests passed through the same stage boundaries used by the future measurement. The pilot validated their 14 ordered boundaries without reading a transaction clock. Both BGV public digests match the B242 archive. The standard digest is also identical. Successive clients received fresh keys and independently created scratch. The native pilot ran on macOS ARM64 with Go 1.25.2 and Lattigo 6.2.0 from `3735d79497c017a530b79d0fa441ecccb585abcd`. Executable SHA-256 `9ac2cec5165d085a66432ceac77e493b4c905e0efae3dc6e9224bb0209e01529`. An earlier untimed build also passed this workload before the dry stage-order checks were added. [B251 evidence](251-cold-reply-plan.md) · [Pilot log](../../benchmarks/batch-253-cold-first-transaction-pilot.log)

The 31 focused Python tests passed, including legacy observer regressions and a synthetic B253 launch record. The synthetic checks validate every one of 72 sample positions, reject altered order, stage time, window and overlay evidence, and disqualify recorded competitors. B242 and B243 retain their own source and launch contracts. The exact archived confirmation replay passed separately. [Observer](../../experiments/observe_cpu_window.py) · [Receipt validator](../../experiments/replay_b253_cold_first_transaction.py)

## Reproduction

```sh
B253_ARCHIVE=benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf
python3.12 -B -m experiments.replay_b253_cold_first_transaction \
  "$B253_ARCHIVE" --verify-summary --require-eligible
python3.12 -B -m experiments.replay_b253_cold_first_transaction \
  --pilot benchmarks/batch-253-cold-first-transaction-pilot-raw.json --verify-summary
python3.12 -B -m unittest experiments.test_b253_cold_first_transaction \
  experiments.test_execution_provenance experiments.test_b239_classifier_transaction

# Prepare from the committed research revision before the exclusive window.
export B253_PREPARED_DIR="$PWD/.check/b253-prepared"
python3.12 -B tools/research_resources.py run --owner mollu-b253-build --kind build \
  --cpu 2 --ram-mib 3000 --scratch-mib 96 --wait-seconds 45 -- \
  python3.12 -B -m experiments.observe_cpu_window prepare \
  --mode classifier-cold-plan --output "$B253_PREPARED_DIR"

# Optional fresh accuracy pilot. No transaction clocks are read in this mode.
export MOLLU_B253_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B253_OVERLAY_SOURCE="$B253_PREPARED_DIR/overlay/plan.go"
export MOLLU_B253_PILOT_RECEIPT="$PWD/.check/b253-pilot-fresh.json"
python3.12 -B tools/research_resources.py run --owner mollu-b253-pilot --kind verification \
  --cpu 1 --ram-mib 2200 --scratch-mib 96 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    cd experiments/quantized
    "$B253_PREPARED_DIR/quantized.test" -test.run "^TestBatch253ColdPlanFirstTransaction$" -test.v -test.count=1
  '
python3.12 -B -m experiments.replay_b253_cold_first_transaction \
  --pilot "$MOLLU_B253_PILOT_RECEIPT" --binary "$B253_PREPARED_DIR/quantized.test"
```

The recorded campaign used the existing scheduler command below with `B253_COORDINATION_EVIDENCE` and `B253_COORDINATION_END_WALL_NS` set from its acknowledged Herdr hold. This reconstructs the launch contract for review. The archived series is closed.

```sh
B253_RESERVATION="$PWD/.check/b253-reservation.json"
B253_SERIES="$PWD/.check/b253-cold-series"
python3.12 -B tools/research_resources.py run --owner mollu-b253-cold --kind measurement \
  --cpu 1 --ram-mib 3000 --scratch-mib 160 --wait-seconds 20 --exclusive \
  --observer-reservation "$B253_RESERVATION" --window-seconds 45 \
  --coordination-evidence "$B253_COORDINATION_EVIDENCE" \
  --coordination-end-wall-ns "$B253_COORDINATION_END_WALL_NS" -- \
  python3.12 -B -m experiments.observe_cpu_window run --mode classifier-cold-plan \
  --prepared "$B253_PREPARED_DIR/prepared.json" --reservation "$B253_RESERVATION" --attempt "$B253_SERIES"
```

The archive retains the exact UUID bundle, prepared receipt, reservation and acknowledgment. Its machine-readable decisions give separate provenance, numerical, timing-eligibility and practical-target outcomes.
