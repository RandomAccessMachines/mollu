# Batch 177 · Full first-block comparison after the dot repair

Both arms passed every recorded accuracy and metadata gate in one
pilot and four independent paired key blocks. The shared-power
candidate saved 22,020,816 serialized key bytes (1.36%). It was
faster in two of four blocks. The 0.48% lower paired median process
CPU misses the frozen practical target. Keep the composed CKKS
implementation as the default reference for this first-block cut.
Retain the repaired shared implementation as a smaller sampled
alternative. It supplies no production timing or security ranking.
[Frozen comparison](177-delayed-first-layer-spec.md) ·
[Pilot](../../benchmarks/batch-177-delayed-first-layer-pilot-raw.json) ·
[Paired diagnostic](../../benchmarks/batch-177-delayed-first-layer-diagnostic-raw.json) ·
[Replay](../../benchmarks/batch-177-delayed-first-layer-replay.json)

The candidate now performs all three query/key folds before its
single rescale. Its rotation keys have the same Q19 cap as the
control's. Both arms share the realized 15 Galois keys and the
encrypted skip within each draw. The q-prefix-dependent input
ciphertexts and relinearization keys are separately issued. The
complete timing starts from those ready encrypted Q/K/V projections
and skip, and includes creation of intermediates, the actual
residual, RMS, MLP and final residual. The common fitted MLP runs
the same schedule in both arms. Setup, key serialization, public
prepared plaintexts, encoding and trusted decode are outside the
packet timer. Each timed packet holds 32 independent two-token pairs
in two physical replicas. Neither arm starts from token encryption.

| Key block | First arm | Composed CPU | Shared CPU | Paired ratio |
| --- | --- | ---: | ---: | ---: |
| 1 | Composed | 5,438.22 ms | 5,325.06 ms | 0.979191 |
| 2 | Shared | 5,373.51 ms | 5,376.07 ms | 1.000476 |
| 3 | Composed | 4,881.65 ms | 4,900.60 ms | 1.003882 |
| 4 | Shared | 5,413.12 ms | 5,358.63 ms | 0.989933 |

The median paired delta is −25.968 ms. Each order stratum has one
improvement and one loss. Each pair is one independent key draw.
The projection, residual/RMS, and MLP paired stage medians are
−16.455, −10.202, and −0.756 ms, respectively. These medians are
computed separately. The comparison changes both the weighted
polynomial and the dot-rescale placement relative to composed.
B176 isolates the precision effect of rescale placement with a
common ciphertext and key. B177 compares complete routes at their
respective provisioning and does not isolate a latency effect.

| Metric | Composed | Shared |
| --- | ---: | ---: |
| Serialized evaluation bank | 1,624,303,966 B | 1,602,283,150 B |
| Serialized encrypted request | 54,529,428 B | 54,005,124 B |
| Serialized encrypted reply | 524,606 B | 524,606 B |
| Largest gap complex error across diagnostic packets and warmups | 4.071e-6 | 6.449e-6 |
| Largest fitted first-block complex error across diagnostic packets and warmups | 3.868e-4 | 4.278e-4 |

The one-smaller-level relinearization key accounts for the entire
bank difference. Both banks still include the reported zero-rotation
entry. Allocation volume rose by a paired median 15.01% (75.51 MB
median paired increase). The prepared coefficient footprint was
159,383,552 B for the common MLP. The measured whole-process maximum
RSS of 4,022,747,136 B spans both arms, keys, preparation and warmup.
It is not isolated residency for either bank.

The two paths have distinct QP exposure. The experiment keeps the
same remaining levels, scale, and sampled numerical output, with
nonzero final head lanes unspecified. Uniform precision, concrete
and joint security, a paid next layer, and full inference are open.
The exact plane and layout proofs from B174 apply unchanged. The
particular rescale precision and complete latency remain measured
properties rather than proof conclusions.

## Reproduce

The pilot and diagnostic used the same Go 1.25.2 arm64 macOS binary,
compiled leaf hashes and Lattigo v6.2.0. The compiled source changes
are at `74f35e5eea449c48640afd75716974061a32ad3c`. Use the B174
environment and pinned public fixtures from its [reproduction
command](174-paired-first-layer.md#reproduce). Use
`MOLLU_B177_MODE=pilot`, a fresh `MOLLU_B177_RECEIPT`, and the test
selector `^TestBatch177DelayedPairLayer$`. Once the pilot passes,
reuse the same prepared binary with `MOLLU_B177_MODE=diagnostic` and
a distinct receipt for the four prospective paired blocks. The
actual diagnostic took 120.41 s. It ran under cooperative exclusive
lease `ef8489e3-3973-4a80-9c89-bb0da75f65d7` inside a 180-second
hold acknowledged by Prune via Herdr. The driver lacks a bound
observer, so the timing is diagnostic even with the reservation.
`python3 -m experiments.replay_delayed_pair_layer` recomputes the
gates, inventories and statistics from the archived observations.
