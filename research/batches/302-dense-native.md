# Batch 302 · Dense BGV qualifies and the pinned CI release misses the gate

Dense early-drop BGV recovered all 40,960 hidden values and all 40,960
original scores exactly in each of two draws. The dense CI-CKKS control
met its hidden gate and the original scored cohorts on both draws.
At release it missed the frozen 0.25 complex-error gate on three and
two synthetic scores, respectively. Every rounded CI score still
matched. The result advances dense BGV and rejects this specific
untuned CI profile for the full input contract.
[Frozen specification](302-dense-native-spec.md) ·
[Native receipt](../../benchmarks/batch-302-dense-native-raw.json)

## Matched computation

Each draw started with 64 degree-one encrypted input columns for one
requester and used the pinned B046 weights through both quadratic
layers. All 4,096 slots carried distinct query positions, in the B301
order of 1,024 archived confirmation rows, 512 pilot rows and 2,560
fixed synthetic rows. The server used one prepared public plan per
profile. Each draw generated a new secret and realized ciphertext mask.
The request and ten degree-four score ciphertexts were encoded into
the tight codec and reopened in process. The round trip checks exact
coefficient and metadata values and separate coefficient backing
arrays. It does not assert deep copies of immutable frame metadata.
BGV restores original scores with the trained joint-head centers and
sum coordinate. CI releases the original individual centered scores.
[B301 finite model](301-full-occupancy-bgv.md) ·
[Go harness](../../experiments/quantized/two_stage_b302_dense_native_test.go)

Both profiles use N = 4,096, empty P, ternary secrets with nonzero
probability 2/3 and discrete Gaussian error with sigma 3.2 and bound
19.2. The original BGV chain is
`(1125899906826241, 33538049, 33292289)`, with T = 147457 and
input scale 1. The native name `bgv-100-early-packed` is inherited,
with the actual sparse codec and packed reply disabled.
CI uses `(288230376150876161, 8273921, 33538049)` and
input scale `83 * 2^22`, preserving the B238 two-drop calculation.
The same payload and accuracy observations leave matched security open.
[B238 CI scope](238-ci-quarter-reply.md) ·
[Actual parameter receipts](../../benchmarks/batch-302-dense-native-raw.json)

## Precision, phase and packets

| Profile | Draw | Maximum hidden error | Maximum confirmation score error | Maximum pilot score error | Maximum synthetic score error | Synthetic scores outside gate |
|---|---:|---:|---:|---:|---:|---:|
| BGV | 0 | 0 | 0 | 0 | 0 | 0 |
| BGV | 1 | 0 | 0 | 0 | 0 | 0 |
| CI-CKKS | 0 | 0.001731453 | 0.212978351 | 0.157572113 | 0.302414598 | 3 |
| CI-CKKS | 1 | 0.001388718 | 0.231062930 | 0.117862810 | 0.402062839 | 2 |

CI errors are absolute complex magnitudes. Its largest error was
score 9 at slot 1907, with observed real value 4006.40206283905
against 4006 and imaginary part about `2.07e-13`. This localizes the
first failed endpoint to synthetic score release. These samples do
not isolate the source between accumulated native errors and final
rescaling. They do not reject a separately qualified public scale or
different CI profile.

The native BGV drop checker verified 901,120 component quotient
coordinates and 163,840 physical phase coordinates across the two
draws. It observed no centered quotient wrap. The degree-two hidden
state at Q1 has field scale 17931, while the degree-four release at
Q0 has scale 118303. The largest physical T-scaled post-drop magnitude
was 713,330,988 at Q1 and 8,225,734,174,722 at Q0. This is sampled
native evidence with masks, separate from the B301 transparent phase
ledger.
[Drop implementation](../../experiments/quantized/two_stage_b240_early_drop_test.go) ·
[Checked receipt](../../benchmarks/batch-302-dense-native-replay.json)

| Profile | Request bytes | Reply bytes | Total bytes | Evaluation-key payload | Qualified draws |
|---|---:|---:|---:|---:|---:|
| Dense BGV | 6,553,632 | 1,280,032 | 7,833,664 | 0 | 2/2 |
| Dense CI-CKKS | 6,946,848 | 1,484,832 | 8,431,680 | 0 | 0/2 |

The actual codec volumes reproduce the B301 prices. The 598,016-byte
difference is against a profile that missed the gate. B301's
16,863,360-byte estimate for two separately real-packed standard CKKS
requests is another structural control, still unqualified on this
input. No latency, resident-memory, or private Transformer inference
comparison ran here.
[Packet accounting and modeled alternatives](301-full-occupancy-bgv.md#complete-packet-model)

## Reproduction

Compiled revision `69aa207747afd53668de9fb31afd5af1eb318146`, Go
1.25.2, Lattigo 6.2.0 and macOS arm64. The cooperative correctness
lease was `1471d9c1-41e7-4728-bf18-02af3ae4a593`. The raw JSON
SHA-256 is `d46a7fb2ace2e73c1a5d165f54e13ad659f55c8245f31488dbc516368702e5a4`.
The driver completed and retained both CI failures. Its Go test
process returning success records execution, while the aggregate
numerical decision in the artifact is false.
[Run log](../../benchmarks/batch-302-dense-native.log)

```sh
output="$(mktemp -d)/native.json"
python3.12 tools/research_resources.py run --owner mollu-b302-native \
  --kind verification --cpu 1 --ram-mib 2600 --scratch-mib 96 --wait-seconds 25 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB \
  MOLLU_B302_SOURCE="$(git rev-parse HEAD)" MOLLU_B302_RECEIPT="$output" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v -run '^TestBatch302DenseClassifier$'
python3.12 -B -m experiments.replay_b302_dense_native --verify
```

The replay recomputes the original public score witnesses and cohort
digests, checks the frame geometry, and verifies the filed drop
counts, moduli and scales. Full decoded arrays and ciphertext words
were checked in the native run and are not retained. It cannot
recalculate every encrypted residual from the archived summary.
[Replay implementation](../../experiments/replay_b302_dense_native.py)

The next comparator is a separately frozen same-Q CI profile with a
public scale chosen from predeclared score headroom and tested on
the same unchanged input. A timing comparison depends on that
qualification or another independently qualified equal-capacity arm.
