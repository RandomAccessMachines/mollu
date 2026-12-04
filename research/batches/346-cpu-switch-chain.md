# B346 · Protected CPU switch chain

**Decision: retain raw native Lattigo for the tested CPU chain.** The eligible protected/native paired median was 1.007484, a 0.748% slowdown. All four key-block medians were slower and seven of eight individual pairs were slower. The candidate missed the frozen 5% latency gate, and it kept the same expanded keys while adding a 3 MiB staging arena. The first eligible campaign closes this comparison. [Frozen protocol](346-cpu-switch-chain-spec.md) · [Bound campaign](../../benchmarks/batch-346-cpu-switch-chain/campaign.json) · [Replay summary](../../benchmarks/batch-346-cpu-switch-chain/summary.json)

## Complete workload

Each arm evaluated twelve specified same-key rotations at nonincreasing Q prefixes, feeding each actual ciphertext to the next operation. Both held the two same realized rotation keys and the original ordered 64-Q, 16-P basis at N=1024, 512 complex slots, and scale 2^40. The native arm used stock `rlwe.Evaluator.Automorphism` directly on the expanded objects. The protected arm used public offline residency planning, bounded synchronous descriptor batches and native lowering. The timer included the logical cache reset, the initial ciphertext copy, all level drops, staging, arithmetic, body additions and permutations. Key generation, arm preparation, plan construction, hashing and the trusted phase checks were outside the online span. The frozen per-step realized outputs define the comparison. An application that needs only the decoded endpoint could fuse the rotations to shift 22 and revisit the drops. [Runner](../../experiments/ckks/prefix_slab_chain_test.go) · [Guarded evaluator](../../experiments/ckks/prefix_slab_batch_test.go)

| Key block | First timed arm | Protected/native paired median | Pair ratios |
|---:|---|---:|---|
| 1 | Native | 1.016903 | 1.001975, 1.031830 |
| 2 | Protected | 1.049282 | 1.054147, 1.044418 |
| 3 | Native | 1.007297 | 1.005697, 1.008898 |
| 4 | Protected | 1.001584 | 0.997098, 1.006070 |

The paired difference median was +0.521 ms, with range −0.204 to +3.590 ms and descriptive IQR +0.332 to +2.403 ms. The ratio range was 0.997098–1.054147 and its descriptive IQR was 1.004766–1.034977. Native-first median was 1.007297; protected-first was 1.025244. The four fresh key draws are the independent blocks. Within-block inputs contribute paired observations, and the quartiles provide a description of this small sample. [Raw paired observations](../../benchmarks/batch-346-cpu-switch-chain/campaign.json)

| Quantity | Native | Protected |
|---|---:|---:|
| Whole-chain median | 69.611 ms | 70.073 ms |
| Arm preparation median | 55.841 ms | 59.174 ms |
| Public residency plan, included in preparation | — | 2.155 ms median |
| Realized expanded source coefficient backing | 10,485,760 B | 10,485,760 B |
| Paired-slab key coefficient arena | 0 B | 3,145,728 B |
| Key coefficient bytes copied into arena per chain | 0 B | 25,001,984 B |
| Chain ciphertext buffers | 2,097,152 B | 2,097,152 B |
| Wrapper-owned arithmetic coefficient scratch | 0 B | 4,980,736 B |
| Go descriptor and request-slice backing | 0 B | 5,376 B + 152,360 B |
| Timed allocation count and allocated bytes | 18,615 / 1,063,104 B | 18,243 / 973,280 B |
| GC collections within each timed span | 0 | 0 |

Common issuance was 43.141 ms median. The protected maps also held 1,920 selected-identity entries across the twelve prepared steps. The named scratch numbers exclude Lattigo-owned pools and the map internals. Allocation deltas describe the timed work in a shared process. Its high-water RSS was 151.406 MiB through qualification and the timed arms together, so it gives no per-arm residency difference. Absolute arm medians and paired differences are independently aggregated. [Memory and setup receipts](../../benchmarks/batch-346-cpu-switch-chain/campaign.json)

## Correctness and observation

All 144 paired checkpoints qualified across four key draws, each with two inputs and a disjoint warmup. Each step compared the protected QP accumulator to the canonical reduction of the native lazy accumulator, the lowering to the result from untouched native lazy words, and the resulting ciphertext to complete native `Automorphism` bit-for-bit. The maximum sampled complex error was `2.43923e-9` against the `1e-5` gate. Timed final hashes and unchanged input hashes agreed with those untimed qualifications. The independent finite replay predicts 2,335 slab terms, 809 hits, 1,526 misses, 78 synchronous arithmetic batches, 426 evictions and 586 promotions per protected chain. Execution matched those counts, its 192-slot cap, and the 160 occupied persistent slots at exit. Both arms did twelve complete lowerings. These are exact replay and sampled implementation checks. Uniform precision, end-to-end refinement and a security-matched profile remain open. [Runtime receipts](../../benchmarks/batch-346-cpu-switch-chain/campaign.json) · [Independent schedule oracle](../../experiments/replay_b346_cpu_switch_chain.py)

The observer bound run `d045d8a6-c513-43ee-b9e9-5fb8bea13d9e` and all sixteen timed observations to clean source `59dfed578293e6400acfe2fd98b57998855815e6`, executable SHA-256 `c3b0631237f34fad2e1e8e7af436780b52ab200b87397e3b20dafec59185bb7a`, actual process, expected configuration and completed artifact hashes. The coordinated 90-second reservation covered both repositories' heavy work. Six sampled process checks, with a maximum gap of 2.117 s, recorded no competing process during the coverage of the 6.381 s launch-to-exit interval. The reservation and samples establish the declared eligibility policy; interference between samples remains outside direct observation. This was the first attempt. The host ran macOS 27.2.1 (26B131), ARM64, Go 1.25.2, Lattigo 6.2.0 and Python 3.12.10. The timed runner set GOMAXPROCS=1, GOMEMLIMIT=1200MiB and GOGC=100. [Launch manifest](../../benchmarks/batch-346-cpu-switch-chain/expected.json) · [Observer](../../benchmarks/batch-346-cpu-switch-chain/observer.json) · [Artifact digests](../../benchmarks/batch-346-cpu-switch-chain/SHA256SUMS)

## Consequence

The CPU experiment includes the cost of gathering and canonicalizing the 25,001,984 staged bytes and maintaining a guarded arena. It does not isolate a stage as the cause of the measured difference. Raw native reads the same realized source directly and already executes one full switch per call. The B344 public device model compares a different boundary. Against B340 it saves 1,633,796 combined calls and adds 285,715,988,480 slab bytes plus 29,169,824 descriptor bytes. The slab-only indifference point is 174,878.62 bytes per avoided call under an equal fixed call price; the descriptor bytes and host gather increase the requirement. This remains a modeled crossover at N=262144 on the planned three-position Prune session. B346 supplies no device runtime evidence. A later CPU residency candidate needs a concrete way to avoid retaining the full expanded source bank alongside its arena. [B340](../../benchmarks/batch-340-prune-cross-prefix.json) · [B344](../../benchmarks/batch-344-prune-reserved-batch.json)

## Reproduction

The existing Python tests and focused Go qualification ran locally. The archived replay verifies completed evidence without rerunning ciphertexts. The bound runner generated fresh cryptographic entropy, so rerunning it gives new key and ciphertext digests.

```sh
python3 -m unittest experiments.test_b346_cpu_switch_chain experiments.test_execution_provenance
python3 -m experiments.replay_b346_cpu_switch_chain
python3 -m experiments.replay_b346_cpu_switch_chain benchmarks/batch-346-cpu-switch-chain
(cd benchmarks/batch-346-cpu-switch-chain && shasum -a 256 -c SHA256SUMS)
python3 tools/research_resources.py run --owner mollu-b346-qualification --kind verification \
  --cpu 2 --ram-mib 2000 --scratch-mib 512 --wait-seconds 30 -- \
  env GOMAXPROCS=2 GOMEMLIMIT=1200MiB go -C experiments/ckks test -v -count=1 \
  -run '^(TestBatch346SwitchChainQualification|TestNativeReservedSlabSwitch|TestNativeReservedSlabRejectsStaleDescriptor|TestPipelineExecutionClassifiesNumericalFailure)$' .
```

Build the unique executable receipt from a clean source checkout. Run the second command only within the acknowledged exclusive reservation described in the [operations guide](../operations.md), using an unused attempt directory.

```sh
python3 -m experiments.observe_cpu_window prepare --mode cpu-switch-chain --output .check/b346-prepared
python3 -m experiments.observe_cpu_window run --mode cpu-switch-chain \
  --prepared .check/b346-prepared/prepared.json --reservation "$MOLLU_RESEARCH_RESERVATION" \
  --attempt .check/b346-attempts
```
