# Batch 256 · The sparse outer descriptor saves setup and misses the cold-plan targets

The first eligible campaign closed both latency questions. With B251 reply reuse in both arms, the generic outer RLWE descriptor lowered the paired median wall time by **3.25%** and won **10 of 12** blocks against stock outer BGV. It missed the frozen threshold of at least 5% and a win in every block. Against packed standard CKKS, the specialized BGV arm was **5.26% slower** in the paired median and won one block. Its **434,176 B** wire saving remained intact. [Frozen protocol](256-outer-rlwe-cold-spec.md) · [Bound campaign and summary](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8)

| Newly built plan and fresh client | Median wall per request | Median process CPU | Median allocated bytes | GC cycles across 24 requests | Native wire |
|---|---:|---:|---:|---:|---:|
| A, packed standard CKKS | 51.183 ms | 51.164 ms | 47,674,084 | 83 | 7,243,840 B |
| B, B251 release and stock outer BGV | 55.772 ms | 55.697 ms | 53,629,488 | 122 | 6,809,664 B |
| C, B251 release and B255 outer RLWE | 53.920 ms | 53.874 ms | 51,963,432 | 110 | 6,809,664 B |

The statistical unit is one block pairing the sums of its two first transactions per arm. All 72 invocations built a new public plan and a fresh client and passed the same output contract. The specialized outer constructor ran once per invocation in C and zero times in A and B. Allocation records cumulative allocated bytes. Process peak residency remains unmeasured. [Paired raw samples](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/campaign.json)

| Contrast | Median wall ratio | Wall IQR | Wall range | Median paired wall delta | Median paired CPU ratio | Faster blocks |
|---|---:|---:|---:|---:|---:|---:|
| C/B | 0.967535 | 0.962411–0.986765 | 0.931650–1.016499 | −3.618 ms | 0.965902 | 10/12 |
| C/A | 1.052641 | 1.043070–1.065231 | 0.965711–1.090908 | +5.400 ms | 1.048450 | 1/12 |
| B/A | 1.085792 | 1.078248–1.095464 | 1.026821–1.119736 | +8.743 ms | 1.085248 | 0/12 |

C/B was 0.964526 with B first and 0.968652 with C first. C/A was 1.044545 with A first and 1.063646 with C first. The C/B exceptions were blocks 7 and 8 under `BCA` and `CAB`. The interval columns describe the observed block ratios. The maximum CKKS hidden, real score and packed complex errors were `8.45677e-5`, `0.0191683` and `0.0221674`. Both BGV arms had zero error in the native hidden and released values before rounding. [Order and statistics replay](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/summary.json)

## Where time changed

| Median per-request stage | A | B | C |
|---|---:|---:|---:|
| Input parameters and sparse projection | 1.577 ms | 12.511 ms | 10.800 ms |
| Joint basis parse and validation | 0.0002 ms | 0.182 ms | 0.188 ms |
| Weighted layers and transport preparation | 0.332 ms | 0.368 ms | 0.343 ms |
| Reply layout preparation | 0.890 ms | 0.980 ms | 0.826 ms |
| Complete public setup | 2.924 ms | 14.112 ms | 12.164 ms |
| Fresh private client setup | 0.241 ms | 0.219 ms | 0.222 ms |
| Encode and encrypt | 20.733 ms | 17.679 ms | 17.762 ms |
| First encrypted layer | 13.294 ms | 10.170 ms | 10.112 ms |

The median paired C−B deltas for two requests were −4.180 ms in input parameters and projection, −4.576 ms in complete public setup, and −3.780 ms in whole-transaction process CPU. The input-parameter stage is the largest measured reduction. C still spent a median 10.800 ms there. That boundary includes the retained outer Q constructor, small BGV message parameters, sparse projection roots and inverse-T setup. Their individual times remain open. The B255 differential establishes which ring constructions disappear and preserves the native computation. Each whole-transaction ratio belongs to its own paired campaign. [B255 constructor evidence](255-sparse-outer-rlwe.md) · [B253 cold-plan baseline](253-cold-first-transaction.md)

Keep the verified specialized descriptor as a scoped implementation option and close this cold-plan promotion test below target. The frozen ranking favors standard CKKS for the first transaction. BGV retains its 5.99% wire advantage and has separate loaded-plan evidence. The strongest remaining cold setup question concerns the retained Q/message construction and sparse projection stage, where a finer boundary can identify whether a further concrete intervention is warranted. Reasonable performance conclusions here use the complete cold transaction. [B243 loaded plans](243-fresh-client-transaction.md)

## Provenance and accuracy pilot

The observer bound all 72 observations to the clean compiled source `29591d7a650e8fbe1934dea3f8bad260ade3f0ff`, both rendered overlays and executable SHA-256 `5fd7347f56e8bbe984b53edc2b23a6b0fb1f80f22b83f376a4bb4f2effddbb94`, byte-identical to the pilot executable. The process ran on macOS ARM64 with Go 1.25.2. The bound launch interval was 4.997 s with five process snapshots, no sampled competitor and a peak observation gap of 2.097 s. The Prune acknowledgment and scheduler reservation cover the observed execution. The runner starts each sample after common cached artifacts are available. Its timing includes fresh plan and client construction through released scores. [Launch manifest](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/expected.json) · [Observer](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/observer.json) · [Coordination receipt](../../benchmarks/batch-256-outer-rlwe-cold/prune-hold.json)

Before timing, all six transactions in the accuracy-only pilot passed. Both BGV arms used B251's private encoder reuse and produced exact hidden values and scores on both 512-query cohorts. The specialized arm constructed the generic outer descriptor exactly once per invocation. Neither control constructed it. [Untimed observations](../../benchmarks/batch-256-outer-rlwe-cold-pilot-raw.json) · [Pilot replay](../../benchmarks/batch-256-outer-rlwe-cold-pilot-replay.json)

| Arm | Passing first transactions | Maximum hidden error | Maximum packed complex error | Native wire |
|---|---:|---:|---:|---:|
| A, packed standard CKKS | 2/2 | `8.8795e-5` | `0.0188283` | 7,243,840 B |
| B, B251 reply reuse with stock BGV outer | 2/2 | 0 | 0 | 6,809,664 B |
| C, B251 reply reuse with B255 outer RLWE | 2/2 | 0 | 0 | 6,809,664 B |

The pilot traversed all 14 ordered B253 stage boundaries without reading a transaction clock. Every invocation issued its own request and decoded its own reply through the same fresh private client. The compiled overlays select the B255 outer constructor in C alone, and select the B251 reply path in both BGV arms. The observer binds both rendered files, the exact command, executable and clean source, and preserves the previous B253 mode. CPython 3.12 replayed the pilot and its retained binary. The targeted verification ran 33 Python tests, including synthetic B256 manifest and arm-accounting checks, and exactly replayed the prior eligible B253 campaign and B255 qualification. The native macOS ARM64 pilot used Go 1.25.2 and Lattigo 6.2.0 at `e7816c2ec71e1f597014f765ca89c98b9dcf984c`, with executable SHA-256 `5fd7347f56e8bbe984b53edc2b23a6b0fb1f80f22b83f376a4bb4f2effddbb94`. [Pilot log](../../benchmarks/batch-256-outer-rlwe-cold-pilot.log) · [B253 observer](253-cold-first-transaction.md) · [B255 native differential](255-sparse-outer-rlwe.md)

## Reproduction and verification

```sh
B256_ARCHIVE=benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8
python3.12 -B -m experiments.replay_b256_outer_rlwe_cold \
  "$B256_ARCHIVE" --verify-summary --require-eligible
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

The following scheduler command records the launch contract for review. At execution, `B256_COORDINATION_EVIDENCE` and `B256_COORDINATION_END_WALL_NS` were the acknowledged Herdr hold and its host deadline. The archive retains the UUID bundle, exact prepared receipt, scheduler reservation and acknowledgment. The first eligible result closed the series.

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

The verification gate replays the archived pilot and the eligible timed result. The archive replay also checks the numerical verdict and the distinct practical-target decisions. It leaves the original measured artifacts intact.
