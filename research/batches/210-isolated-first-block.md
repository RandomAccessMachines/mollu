# Batch 210 · Scalar P8 uses less memory and misses the latency rule

The separately loaded scalar P8 first block saved **142,611,120 B of serialized evaluation keys** and **242,884,608 B of median worker peak RSS** against the smaller B177 delayed P15 deployment. The only started campaign was eligible. It measured 7.57% lower paired median wall time and 7.54% lower paired median process CPU time. Scalar P8 won three of the four independent blocks on both metrics. The frozen rule required a lower median of at least 5% and a win in every block. Retain scalar P8 as a smaller sampled deployment. The result closes this latency comparison with the frozen target missed. [Frozen protocol](210-isolated-first-block-spec.md) · [Raw campaign](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/campaign.json) · [Replay summary](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/summary.json)

## What the comparison executed

Delayed P15 uses B177's `shared_weighted` P47 projection, delaying all three Q19 dot folds until the common rescale. Its trained block uses P15 RMS inversion, followed by the original MLP and final residual. Scalar P8 uses the B209 composed projection and broadcasts the frozen degree-eight head-zero polynomial using the fixed Lattigo scalar addition receiver. It uses the same MLP and final residual. The two 20-prime chains have different ordered Q bases. Their P basis, ring degree 32,768, physical 16,384 complex slots, public six-tensor interface and head-zero output contract agree. The last output has level zero and scale 2^34. Delayed and scalar consume V at levels 14 and 12 respectively. Their skip inputs arrive at levels 12 and 11. Both omit the unused identity Galois key and load fourteen Galois keys and one relinearization key. [Delayed control](177-delayed-first-layer.md) · [Scalar receiver](209-scalar-metadata.md) · [Actual manifests](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/records)

Each draw uses one fresh secret sampled and represented in both bases. The issuer checks every compatible secret limb and shares five low-cap Galois keys by exact material identity. Both arms encrypt the same public input values independently on their actual bases. The two occupied packets and the disjoint warmup contain 65 distinct public pairs in total. Timed packets contain 32 pairs each in two replicas. The checker accepted all 24 packets, including the eight untimed warmups, and matched every loaded input and emitted stage fingerprint. The largest trained-layer complex errors were `5.1373e-4` for delayed and `4.9205e-4` for scalar under the `2e-3` gate. Maximum inactive post-gamma magnitudes were `2.9522e-6` and `3.0893e-6` under `5e-4`. These are sampled correctness results for the trained first-block release. [Trusted checks and deployment receipts](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/campaign.json)

## Paired time and isolated resources

Each row reports the sum of two timed packets. The four key draws are the independent units. D denotes delayed P15 and S denotes scalar P8.

| Draw order | D wall (s) | S wall (s) | S/D wall | D CPU (s) | S CPU (s) | S/D CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D, S | 10.573 | 9.806 | 0.927455 | 10.584 | 9.816 | 0.927469 |
| S, D | 10.658 | 9.806 | 0.920093 | 10.658 | 9.813 | 0.920686 |
| D, S | 9.626 | 9.786 | 1.016650 | 9.623 | 9.795 | 1.017822 |
| S, D | 10.688 | 9.845 | 0.921106 | 10.691 | 9.855 | 0.921761 |

The paired median wall ratio is `0.9242803` with descriptive quartiles `[0.9208524, 0.9497538]` and median difference `−0.805106 s`. CPU is `0.9246150` with quartiles `[0.9214925, 0.9500569]` and median difference `−0.802049 s`. Delayed-first medians are `0.972053` wall and `0.972645` CPU. Scalar-first medians are `0.920599` and `0.921224`. Each order stratum has two observations. The third draw loses by 0.160 s wall and 0.172 s CPU. The design cannot resolve the source of that block variation. [Paired observations and per-packet allocation](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/summary.json)

| Isolated deployment metric | Delayed P15 | Scalar P8 |
| --- | ---: | ---: |
| Key coefficient payload (B) | 1,572,864,000 | 1,430,257,664 |
| Serialized keys actually loaded (B) | 1,572,921,750 | 1,430,310,630 |
| Six encrypted request tensors per packet (B) | 54,005,124 | 51,383,604 |
| Public MLP and gamma coefficient capacity (B) | 166,199,296 | 165,675,008 |
| Median post-load Go heap after GC (B) | 1,584,310,064 | 1,441,692,584 |
| Median RSS high-water at post-load (B) | 1,605,918,720 | 1,462,812,672 |
| Median RSS high-water after public preparation (B) | 2,616,606,720 | 2,472,509,440 |
| Median RSS high-water after last online span (MiB) | 3237.03 | 3005.40 |
| Median RSS high-water through completion checkpoint (B) | 3,397,468,160 | 3,154,583,552 |
| Median online allocated bytes per timed packet (B) | 578,215,952 | 503,181,604 |
| Median bank load and integrity check while streaming (s) | 1.067 | 0.967 |
| Median public preparation (s) | 0.478 | 0.470 |

The key coefficient saving is 136 MiB and the serialized saving is 9.07%. The decoder and process runtime also contribute to heap and RSS. RSS is a cumulative high-water mark sampled at the declared points. The last online point includes prior setup and previously exported diagnostics. The completion checkpoint follows the final export. Issuance and validation ran outside these workers. Issuer preparation, including key generation, key and input serialization, and input encryption, took a median 5.789 s and 5.003 s per arm. The worker read from files issued before the campaign with ordinary filesystem cache behavior. No timed span recorded GC. The runtime events logged 29 and 28 rescales per packet respectively. These distinct pipelines have different upstream and RMS work. A single stage cannot be assigned the observed whole-block timing difference. [Preliminary untimed qualification](../../benchmarks/batch-210-isolated-qualification/replay.json) · [Worker source](../../experiments/quantized/stories_b210_isolated_worker_test.go)

## Provenance and precision scope

One eligible 153.132-second launch used the shared 300-second exclusive reservation `b123c950-0d98-44be-9802-9f0e181fd4c9` and Prune's acknowledged hold. The existing process policy sampled `ps` every two seconds and observed zero competing observations across 77 snapshots with a maximum gap of 2.110 s. The provenance replay verifies the UUID, manifest, issued bank and request digests, exact binary, controller and eight worker PIDs and intervals, bound warmup and timed offsets, source leaves, completion and artifact hashes. The reservation and sampled observer cover cooperative work and detectable competitors at the sampling times. [Launch manifest](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/expected.json) · [Prune hold](../../benchmarks/batch-210-isolated-first-block/prune-hold.json) · [Observer record](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/observer.json)

The head-zero broadcast argument and constant receiver correspondence keep the B205/B209 scopes. B210 adds a sampled deployment observation and a benchmark against the stronger delayed configured path. Joint security of the exposed low and high evaluation-key families, uniform decoded precision, and backend refinement still require separate analysis. The evidence concerns this isolated first block. A future joint comparison would need to preserve the actual released key inventory and the downstream output contract. [Ideal broadcast proof scope](205-broadcast-inverse.md) · [Corrected scalar operation](209-scalar-metadata.md)

## Reproduction

The compiled source was `510006227e2c71cd70575fa1cf04208677a7b0b4` with 124 executing source digests. Executable SHA-256 `9641c86e231cae26d865e42d801daa50d5a0042159a71fbd75f640017de6e734`. Campaign SHA-256 `d81105f62d1e990352af89cf2eefba9626db9f320c201a662173d49c33424c33`. The baseline qualification used Go 1.25.2 and pinned Lattigo v6.2.0 on Apple M1 Max macOS 27.2.1 arm64. The campaign used the same environment, GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=4000MiB. Issuance and correctness qualification ran outside the measurement reservation. Four independent native key draws used fresh entropy and a frozen public corpus.

```sh
trial=benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6
python3.12 -B -m experiments.observe_b210_isolated_first_block audit "$trial" --verify-summary
python3.12 -B -m experiments.replay_b210_isolated_first_block \
  benchmarks/batch-210-isolated-qualification/qualification.json \
  | diff - benchmarks/batch-210-isolated-qualification/replay.json
python3.12 -B -m unittest experiments.test_b210_isolated_first_block
```

The executable entries are `prepare`, `bind` and `run` in the observer module. The Go test accepts `MOLLU_B210_MODE=issue` with a fresh private absolute `MOLLU_B210_ROOT`, a `MOLLU_B210_DRAWS` value of `1` for mode `qualify` or `4` for `campaign`, the five public fixture paths pinned in the expected manifest, and the archived Go settings. From `experiments/quantized`, issue with the already prepared binary and `-test.run '^TestBatch210IsolatedFirstBlock$' -test.count=1 -test.v`. Bind the four issued blocks to that same executable before the run. The observer requires a fresh allocator reservation and an acknowledged hold. Published artifacts contain measurements, public parameters and hashes. The streamed keys and ciphertexts stay in private scratch. [Launcher source](../../experiments/observe_b210_isolated_first_block.py) · [Issuer and validator source](../../experiments/quantized/stories_b210_isolated_deployment_test.go)
