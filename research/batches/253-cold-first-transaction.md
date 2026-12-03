# Batch 253 · Cold-plan classifier qualification

The three-arm first-transaction harness passed its accuracy-only pilot. Each arm built a fresh public plan and private client for both confirmation cohorts. Both BGV arms gave exact hidden and final values. The B251 client issued each request with the same private encoder it later used for release. Standard CKKS passed the same gates with maximum packed complex error `0.0145702`, below `0.25`. **Cold-plan timing is pending the coordinated CPU window.** [Frozen protocol](253-cold-first-transaction-spec.md) · [Qualification receipt](../../benchmarks/batch-253-cold-first-transaction-pilot-raw.json) · [Executable replay](../../benchmarks/batch-253-cold-first-transaction-pilot-replay.json)

| Pilot arm | Passing requests | Wire per request and reply | Maximum hidden error | Maximum packed complex score error |
|---|---:|---:|---:|---:|
| A, packed standard CKKS | 2/2 | 7,243,840 B | `6.7382e-5` | `0.0145702` |
| B, early BGV with original reply setup | 2/2 | 6,809,664 B | 0 | 0 |
| C, early BGV with B251 reuse | 2/2 | 6,809,664 B | 0 | 0 |

All six requests passed through the same stage boundaries used by the future measurement. The pilot validated their 14 ordered boundaries without reading a transaction clock. Both BGV public digests match the B242 archive. The standard digest is also identical. Successive clients received fresh keys and independently created scratch. The native pilot ran on macOS ARM64 with Go 1.25.2 and Lattigo 6.2.0 from `3735d79497c017a530b79d0fa441ecccb585abcd`. Executable SHA-256 `9ac2cec5165d085a66432ceac77e493b4c905e0efae3dc6e9224bb0209e01529`. An earlier untimed build also passed this workload before the dry stage-order checks were added. [B251 evidence](251-cold-reply-plan.md) · [Pilot log](../../benchmarks/batch-253-cold-first-transaction-pilot.log)

The existing observer prepares the B253 binary with a source-bound overlay and binds each launch to the exact compiled overlay, executable, clean revision, arm order, inputs and BGV joint-basis fingerprint. B242 and B243 retain their own source and launch contracts. The 31 focused Python tests passed, including legacy observer regressions and a synthetic B253 launch record. The synthetic checks validate every one of 72 sample positions, reject altered order, stage time, window and overlay evidence, and disqualify recorded competitors. These tests supply harness verification. The first eligible cold comparison still requires a real exclusive reservation. [Observer](../../experiments/observe_cpu_window.py) · [Receipt validator](../../experiments/replay_b253_cold_first_transaction.py)

## Reproduction

```sh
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

After the acknowledged Herdr hold confirms Mollu, Prune and other substantial work are idle, set `B253_COORDINATION_EVIDENCE` and `B253_COORDINATION_END_WALL_NS` to the actual acknowledgment and its host wall-clock limit. Launch the existing observer through the scheduler. Preserve its UUID directory even when a launch is rejected.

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

Pass the resulting UUID directory to `python3.12 -B -m experiments.replay_b253_cold_first_transaction <bundle> --require-eligible` before drawing any timing conclusion. Numerical failures and isolation failures keep independent labels. The next experimental decision is the paired C/B whole-transaction comparison under the frozen target, with C/A as the matched-contract deployment comparison.
