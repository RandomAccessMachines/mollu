# B306 · Dense BGV wins the qualified fresh-client comparison

Dense early-drop BGV was **20.06% faster in paired median wall time**
than qualified, recentered CI-CKKS in the 4,096-query two-stage
classifier. BGV won all twelve fresh-key blocks and used **598,016
fewer tight packet bytes (7.09%)** per complete request and reply.
Both arms passed every hidden and final score gate. The first eligible
campaign met the frozen joint target and closed the series.
[Frozen protocol](306-recentered-dense-client-spec.md) ·
[Raw and replayed result](../../benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d)

## Complete request boundary

| Preloaded CPU plan | Median wall | Median process CPU | Median allocated bytes | GC cycles across 12 timed requests | Request + reply bytes |
|---|---:|---:|---:|---:|---:|
| Dense early-drop BGV | 62.634 ms | 62.717 ms | 45,232,504 | 18 | 7,833,664 |
| Dense recentered CI-CKKS m166 | 78.357 ms | 78.443 ms | 58,986,656 | 22 | 8,431,680 |

The primary paired wall ratio is `0.799401685`. Its descriptive IQR
is 0.790727–0.803927 and its range is 0.454464–0.821562.
The paired median BGV minus CI difference was −15.671 ms wall and
−15.640 ms process CPU, with median CPU ratio 0.800035.
BGV-first and CI-first wall ratios had medians of 0.799402 and
0.799066, respectively. The twelve independent key blocks share
the same frozen public input, so their variation concerns realized
keys and execution conditions at fixed inputs.
[Paired wall and CPU observations](../../benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d/summary.json)

Both plans used N4096 with 4,096 occupied real query positions and
every request used a single fresh private key. The server computed
both original nonlinear layers under encryption with empty P and
zero evaluation-key bytes. A used the B302 early BGV Q chain and
T = 147457. B used the B305 CI chain
`(288230376150876161,8273921,33538049)` and input scale
`166 * 2^22`. The independently qualified centers were bound to
the server's final bias and the client's original-score release.
Both arms decrypted ten serialized degree-four ciphertexts at Q0,
using full-dimension reply decoders. Each measured workload returned
40,960 integer scores.
[B302 native BGV scope](302-dense-native.md) ·
[B305 CI qualification](305-ci-recenter.md) ·
[Native transaction](../../experiments/quantized/two_stage_b304_dense_fresh_client_test.go)

The clock included fresh client key and private-codec setup,
encoding and encryption, both layers and drops, request and reply
serialization and opening, decryption, center restoration and rounded
score delivery. Each timed pair has one request per arm after a
full warmup on the separate B303 roster. All 24 warmups and 24
timed requests checked fresh keys and exact frame round trips.
The 64-column tight requests were 6,553,632 B and 6,946,848 B.
The ten-column replies were 1,280,032 B and 1,484,832 B.
These are in-process packet lengths. Allocation measures cumulative
bytes, separately from working-set residency or peak RSS.

The independently reviewed m166 qualification addressed the m96 gate refusal
seen in B304. In B306 the worst CI hidden and original final complex
errors were 0.000364 and 0.105359 on timed inputs and 0.000440 and
0.124313 on warmups. Both CI cohorts and every synthetic input met
the same 0.25 gate and returned all correct rounded integers.
BGV was exact before rounding throughout. B305's independently
checked repeated-row counterexample still limits m166 to its
declared sampled workload. The experiment leaves uniform
decoded precision and matched cryptographic security open.
[B304 m96 refusal](304-dense-fresh-client.md) ·
[B305 repeated-row obstruction](../reviews/batch-305-independent.md)

## Stage attribution

| Median timed stage | Dense BGV | Recentered CI-CKKS |
|---|---:|---:|
| Private client setup | 0.282 ms | 0.361 ms |
| Input encode and encrypt | 31.972 ms | 42.470 ms |
| Request pack and open, separate medians summed | 6.915 ms | 7.314 ms |
| First encrypted layer | 12.304 ms | 16.414 ms |
| Second encrypted layer | 8.638 ms | 9.148 ms |
| Reply pack and open, separate medians summed | 0.936 ms | 1.069 ms |
| Decrypt and release | 1.239 ms | 1.681 ms |

Input encoding plus encryption and the first encrypted layer show
the largest differences in the stage medians. The wall medians use
each complete request. The public preparation outside that span
took 8.856 ms for BGV and 2.920 ms for CI in this one process.
This comparison measures preloaded execution. Cold start, physical
network time, peak memory and GPU performance remain unmeasured.

CI's longest request was zero-based block 6 at 135.927 ms wall
and 106.134 ms process CPU. Its input encoding plus encryption
took 60.940 ms and its first layer took 42.761 ms, 18.469 ms and
26.347 ms above their respective CI medians. Two collections
fell within the observed CI range of one to three. The stage and GC
counters identify where elapsed time rose. They leave its cause
undetermined. The primary result keeps this entire block. As a
descriptive sensitivity check, the other eleven give median
wall ratio 0.799765 with every BGV request faster.
[Complete stage and allocation data](../../benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d/campaign.json)

## Observation and reproduction

The eligible run used Apple M1 Max, macOS arm64, Go 1.25.2 and
Lattigo 6.2.0, with GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=2200MiB.
The observer bound the prepared executable, clean compiled revision
`0af935d8fc096bf052d84b448da8e5ade8ad6641`, exact B305 native
and review digests, process identity and completion artifacts.
Executable SHA-256 is
`f7f7e6ae19b3149fb242327f86eb4479777b6347377e6aaf649c5eee32e4f4e1`.
Campaign SHA-256 is
`bdeec51eac2691e7e4a9cee5062ff10a9f43d0b7eb838407645d2b048cfe782c`.
Five process observations found zero sampled competitors over
4.383 seconds from launch to exit, with a maximum gap of 2.115
seconds. The coordinated reservation covered the full interval.
The replay checks all 24 timed samples, each corresponding
warmup and the frozen alternating order.
[Prune acknowledgment](../../benchmarks/batch-306-recentered-dense-client/prune-hold.json) ·
[Reserved execution](../../benchmarks/batch-306-recentered-dense-client/reservation-1.json) ·
[Exact command and environment](../../benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d/expected.json) ·
[Observer record](../../benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d/observer.json)

```sh
bundle=benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d
python3.12 -B -S -m experiments.replay_b304_dense_fresh_client \
  "$bundle" --verify-summary --require-eligible
```

This replay matches the archived summary. Both native public-plan
descriptors passed their separate scale and wire regression.
The 30 focused observer and dense-campaign checks passed.
The exact B304 and B243 archive replays also passed.
The native invocation prepared `quantized.test` and used
`-test.run=^TestBatch306RecenteredDenseClient$ -test.v -test.timeout=10m -test.count=1`
inside the bound `classifier-recentered-dense-client` launch.
The run used the retained launcher and its 60-second reservation.
B306 establishes a deployment comparison for this loaded CPU
classifier with fragile profiles excluded by the same frozen
accuracy rule. It leaves whole Transformer, security-matched
throughput and general circuit advantages open.
[Prepared launcher](../handoffs/b306-recentered-dense-client.md) ·
[Public-plan regression](../../benchmarks/batch-306-recentered-dense-client/public-plan.log)
