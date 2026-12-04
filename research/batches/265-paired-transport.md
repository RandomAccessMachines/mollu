# Batch 265 · Paired-head contraction beats both compact CKKS controls on CPU

The first eligible campaign found that paired-head sharding
reduced the complete prepared transaction's paired median
wall time by **21.58%** against the faster shared-head DuetFHE
control and **30.37%** against the independently folded control.
It won every block against both. Its median cumulative Go
allocation was **16.10%** lower against the faster control. Each
arm sent exactly **1,706,258 B** of ciphertexts per request with
the same realized key union per draw. Retain the shard path as
the prepared CKKS control at this transport boundary. The timed
scope ends with the residual and energy ciphertexts, before
inverse RMS or an encrypted layer. The encrypted layouts differ.
[Frozen protocol](265-paired-transport-spec.md) ·
[Bound summary](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14/summary.json) ·
[Independent review](../reviews/batch-265-independent.md)

| Arm | Median wall per transaction | Median process CPU | Median allocated bytes | GC cycles over 24 | Request and reply |
| --- | ---: | ---: | ---: | ---: | ---: |
| A, independently folded two-cut DuetFHE | 20.522 ms | 20.534 ms | 12,046,872 | 12 | 1,706,258 B |
| B, paired-head shards | 14.192 ms | 14.196 ms | 9,662,140 | 19 | 1,706,258 B |
| C, shared-head two-cut DuetFHE | 18.176 ms | 18.177 ms | 11,516,548 | 16 | 1,706,258 B |

| Contrast | Paired median wall ratio | IQR | Range | Median difference over two transactions | Faster blocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| B/A | 0.696271 | 0.686797–0.707250 | 0.670322–0.719721 | −12.376 ms | 12/12 |
| B/C | 0.784214 | 0.780448–0.786589 | 0.745568–0.810154 | −7.805 ms | 12/12 |
| C/A | 0.887481 | 0.877243–0.901111 | 0.854698–0.948668 | −4.639 ms | 12/12 |

Each block uses one independently drawn key and the fixed
logical 32-query Stories260K fixture twice per arm. Each request
has fresh symmetric randomness. For B/C, the median is 0.784843
with B before C and 0.784214 with C before B. For B/A those
medians are 0.698640 and 0.696271 respectively. The quartiles
describe the 12 paired block ratios. The timed B evaluation
stage has a 10.246 ms median, with 14.285 ms in C and 16.690 ms
in A. Everyone runs the encode, encrypt, serialize and reopen
paths. A median stage total should be reconstructed from each
observation before aggregation. GC counts vary by arm and process
state. Allocation reports the cumulative bytes charged inside
the online span. Peak RSS and externally loaded residency remain
unmeasured. [Raw samples and order](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14/campaign.json)

## Why the stronger comparator matters

C uses the exact phase expression `U+iV + conj(U-iV) + 2O` to
share the high head fold. Halving the scale of the first prepared
operand keeps its final Q0 energy scale identical to B264. Its
one-product dual-lane square uses DuetFHE's cyclotomic phase
change. An integer `ScaleUp` gives the Q1 residual its original
scale. The shared-head change passes the same gate and gives a
separate 11.25% paired median improvement over A. B still sums
both input products before one head relinearization and uses a
same-operand energy square rather than a dual-lane tensor. Its
time advantage under these schedules survived the strengthened
comparison. Complex packing and the dual-lane square are known
techniques. The result is a workload-specific CKKS contraction
and comparison, with no claim of a new encryption scheme.
[DuetFHE §III-A](https://arxiv.org/html/2611.29350v2#S3.SS1) ·
[Matched key accesses and scale checks](264-matched-paired-chunk.md)

All 36 warmups and 72 timed observations passed. The worst
complex sample errors against the model for A, B and C were
`3.232713e-4 / 1.919733e-4`, `3.173414e-4 / 1.932939e-4`, and
`3.257766e-4 / 1.995878e-4` for the residual and energy. The pilot
replays all 49,152 physical values with exact squared error
checks. Timing evidence retains checked numerical summaries,
metadata and output identities. All three use the same ordered
Q and P, sampler laws and real issued key bank. Its seeded objects
total 2,360,656 B and its expanded coefficients 4,718,592 B. Those
bytes plus the ciphertexts make 4,066,914 B for a first transfer
with the common union. The metric excludes key generation and
expand time. Different ciphertexts and a common key bank alone
give no joint evaluation-key security proof or uniform precision.
[Exact complex pilot replay](../../benchmarks/batch-265-paired-transport-pilot-replay.json) ·
[Output and key manifests](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14/campaign.json)

The observer binds 72 samples to clean source
`57ff0d9b452b6f2fa077ad48575719e8ca60e0cd`, the prepared executable
SHA-256 `4b099a7496a88fe67f96dbd0271f8f4dcf3a4b83a0593757f43107a93024405b`,
and the exact fixture/configuration. Go 1.25.2 and Lattigo v6.2.0
ran on macOS 27.2.1 ARM64 with `GOMAXPROCS=1`, `GOGC=100`, and
`GOMEMLIMIT=3000MiB`. The Herdr-acknowledged exclusive allocation
covered the 2.699 s launch-to-exit interval. Four process checks
with maximum gap 2.101 s recorded no competing process. This
is sampled host observation in the declared reservation.
[Executable receipt](../../benchmarks/batch-265-paired-transport/prepared.json) ·
[Launch](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14/expected.json) ·
[Observer](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14/observer.json) ·
[Prune acknowledgment](../../benchmarks/batch-265-paired-transport/prune-hold.json)

## Reproduction

```sh
archive=benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14
python3.12 -B -m experiments.replay_b265_paired_transport "$archive" --require-eligible
python3.12 -B -m experiments.replay_b265_paired_transport \
  --pilot benchmarks/batch-265-paired-transport-pilot.json

# Use an isolated clean checkout and a new output directory.
out="$PWD/.check/b265-reproduction"
python3.12 -B tools/research_resources.py run --owner mollu-b265-prepare --kind build \
  --cpu 2 --ram-mib 3100 --scratch-mib 128 --wait-seconds 40 -- \
  python3.12 -B -m experiments.observe_cpu_window prepare --mode rms-paired-transport --output "$out"
source_rev=$(git rev-parse HEAD)
(cd experiments/quantized && env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=3000MiB \
  MOLLU_B265_SOURCE="$source_rev" MOLLU_B265_PILOT="$out/pilot.json" \
  "$out/quantized.test" -test.run '^TestBatch265PairedTransport$' -test.v -test.count=1)

# Set hold and hold_end to the fresh coordinator acknowledgment and its end in Unix ns.
python3.12 -B tools/research_resources.py run --owner mollu-b265 --kind measurement \
  --cpu 1 --ram-mib 3100 --scratch-mib 160 --wait-seconds 20 --exclusive \
  --observer-reservation "$out/reservation.json" --window-seconds 45 \
  --coordination-evidence "$hold" --coordination-end-wall-ns "$hold_end" -- \
  python3.12 -B -m experiments.observe_cpu_window run --mode rms-paired-transport \
  --prepared "$out/prepared.json" --reservation "$out/reservation.json" --attempt "$out/series"
```
