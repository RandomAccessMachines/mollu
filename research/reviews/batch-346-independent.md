# B346 independent review · Same-key CPU switch chain

Reviewed source `59dfed578293e6400acfe2fd98b57998855815e6` from original freeze `4e7ab7e` and pre-measurement timing clarification `58d6e96`.

The workload follows the frozen twelve-operation deck. Each arm copies the paired input into its own two reusable ciphertext buffers, then uses its own preceding ciphertext with a nonrescaling level drop. The B346 chain ends at level 14 after a cumulative shift of 22 slots. Both arms use the exact same two expanded Galois key objects issued inside the key block. The native arm calls stock `Automorphism` directly and pays the initial ciphertext copy and ordinary chain operations without a packed-key copy. The protected arm prepares an offline public next-use plan and pays decomposition, zeroing, slab staging, descriptor checks, accumulation, lowering and permutation. The declared timer includes the logical empty-cache reset. It preserves allocated buffers and leaves unused key words untouched. The chain is a fixed-switch test of the backend. If only the final plaintext rotation were required, a single composite rotation with a different key would be a separate workload and baseline. [Frozen workload](../batches/346-cpu-switch-chain-spec.md) · [Native chain and qualification](../../experiments/ckks/prefix_slab_chain_test.go)

Native checkpoints are deep-copied before their backing buffers can be reused. Protected checkpoints compare every ciphertext word and metadata field to the corresponding native result, separately checking its prefix, scale, degree, slot dimensions and NTT representation. The untimed protected qualification also compares canonical raw QP and both lowered components against the stock lazy product on each actual evolving input. The finite complex gate uses the cumulative shift at each step over all 512 slots. The comparator keeps an immutable original input and compares each timed final digest against its separately qualified output. Both paths run their disjoint warmup, and the four key-block orders alternate. Qualification and hashing are outside online time. Repeated samples within a key block are dependent observations.

My independent forward-queue replay gives 2,335 required slabs, made up of 809 hits and 1,526 misses, with 28 hit batches, 50 miss batches, 426 evictions and 586 promotions. Each chain performs 12 lowerings and ends with 160 persistent pages. The peak is 192 populated slots and a protected chain stages 25,001,984 B at N1024. Both paths share 10,485,760 B of expanded key coefficients. The protected arm additionally owns 3,145,728 B of slab backing and 4,980,736 B of named coefficient scratch. Both own 2,097,152 B of chain buffers. The protected descriptor and plan structures are separate. Whole-process high-water RSS covers both arms and qualification work. These logical counts and named array sizes establish neither latency nor separate deployment peaks. [Exact work replay](../../experiments/replay_b346_cpu_switch_chain.py)

The new mode uses the common execution envelope and validates the exact manifest before launching the committed CKKS binary. The wrapper checks source identity before and after compilation and at launch. The runner binds the executable hash, configuration, environment, arguments, PIDs and manifest hash. Replay requires sample timing inside this process, the correct executable name, full observed interval coverage, the reservation and the completion hashes. It also checks all 16 samples against the frozen key/input pairing, arm order and work. I reproduced a process-local draft alias between a mutable expected configuration and its validation target. The final source copies fresh nested configuration data and checks that changing it leaves the policy intact. The old manifest, stale-window, wrong-hash, missing-completion and observational coverage regressions still pass. [Execution validation](../../experiments/execution_provenance.py) · [CPU observer](../../experiments/observe_cpu_window.py) · [Mode regressions](../../experiments/test_b346_cpu_switch_chain.py)

On macOS ARM64, Go 1.25.2 and Lattigo 6.2.0, an independent untimed key block passed thirty-six encrypted checkpoints on three distinct fixtures. Its final-checkpoint maxima ranged from 1.98e-9 to 2.32e-9 in complex magnitude. Both B345 controls and the B342 control passed. The pre-existing provenance and B346 validation suites passed 28 Python 3.12.12 tests. These checks ran under cooperative verification lease `c2b2086f-2ac0-42ad-91f5-a5f01bb5678b`.

The B340–B344 device crossover's 174,878.62 B per avoided call concerns incremental slab bytes alone. Adding the descriptor upload bytes raises the figure to 174,896.47 B. This arithmetic concerns the full Prune session shape and the modeled transfer ABI. The CPU native arm reads the original key material in process. Its matched latency decision requires the separate observer-bound campaign.

```sh
GOMAXPROCS=1 GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off \
  go -C experiments/ckks test \
  -run '^Test(Batch346SwitchChainQualification|NativeReservedSlab(Switch|RejectsStaleDescriptor)|NativePrefixSlabSwitch)$' -count=1 -v
python3.12 -B -m unittest experiments.test_b346_cpu_switch_chain experiments.test_execution_provenance
python3.12 -B -S -m experiments.replay_b346_cpu_switch_chain
```

## Bound campaign result

The first started campaign completed under run `d045d8a6-c513-43ee-b9e9-5fb8bea13d9e` and reservation `6647dcd1-ffa8-4d42-936c-d0ca387a4060`. The protected arm missed both parts of the frozen latency gate. The median paired protected/native ratio was **1.0074839394** with a median difference of **+520,896 ns**. One of eight pairs favored protected, and all four key-block median ratios exceeded one. The native and protected absolute medians were 69,611,021 and 70,073,062.5 ns, respectively. These are eight within-key pairs from four fresh key blocks.

| Key block | First arm | Pair 1 native / protected (ns) | Pair 2 native / protected (ns) | Block median ratio | Block median difference (ns) |
|---|---|---:|---:|---:|---:|
| 0 | Native | 69,900,000 / 70,038,083 | 69,482,875 / 71,694,541 | 1.016902906 | +1,174,874.5 |
| 1 | Protected | 66,307,917 / 69,898,292 | 66,979,875 / 69,954,958 | 1.049282285 | +3,282,729 |
| 2 | Native | 69,741,750 / 70,139,041 | 69,562,458 / 70,181,417 | 1.007297245 | +508,125 |
| 3 | Protected | 70,267,625 / 70,063,708 | 69,659,584 / 70,082,417 | 1.001583993 | +109,458 |

Median paired ratios were 1.007297245 for native-first and 1.025243778 for protected-first. The descriptive range was 0.997097995 to 1.054147003. Across all 144 qualified checkpoints the maximum finite complex error was 2.439227892e-9. All 16 timed chains matched their corresponding qualified final ciphertext digest and retained the paired input digest.

The independently recomputed campaign and expected manifest hashes are `4e37720b30460bc9ac25a0b50fa81cce0941caa41117654a25ad9ef6c7d2798c` and `6e68f5affcc6d042eeadc14fabe1fc6eef920fad840dd84c33d504cd8b533ba8`. I verified the still-present executable against `c3b0631237f34fad2e1e8e7af436780b52ab200b87397e3b20dafec59185bb7a` and matched the runner's PID and parent PID to launch. The observer covered a 6.380724041-second campaign inside the 90-second reservation, with six checks including four live process witnesses and a maximum 2.116541791-second observation gap. Each process check parsed and reported zero competing heavy processes. The exit was normal and the byte hashes of the report, process log and observations verified. The scheduler and sampled observer establish eligibility under this protocol.

The online allocation deltas were identical across samples within each arm. Native recorded 18,615 allocations totaling 1,063,104 B per chain. Protected recorded 18,243 totaling 973,280 B. Both recorded zero online collections. Those counters compare snapshots surrounding the online reset and chain, with issuance, preparation, logical planning, hashing and qualification outside the timer. The protected arm held an additional 8,284,200 B across named arena, scratch, descriptor and request-slice backing, plus separate plan-selection metadata. Both arms retained the same expanded source bank. The 158,760,960 B (151.40625 MiB) process high-water mark includes both arms and preparation and qualification activity. The raw receipt cannot resolve a per-arm peak. The result closes this copied-slab CPU comparison against raw-key execution; the device dispatch crossover remains a separate model.

All five archival artifact hashes verify, and replay from the archive reproduced the published summary byte for byte. [Archival bundle](../../benchmarks/batch-346-cpu-switch-chain/) · [Batch report](../batches/346-cpu-switch-chain.md)

```sh
python3.12 -B -S -m experiments.replay_b346_cpu_switch_chain benchmarks/batch-346-cpu-switch-chain
```
