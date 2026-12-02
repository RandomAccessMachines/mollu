# Independent review of Batch 018

The review starts at `878a0a3` and preserves the two-draw Batch 017
decision. I replayed its published storage catalog and deployment
summary byte-for-byte. The earlier eligible 3.73% paired reduction
belongs to the Batch 016 asymmetric all-grouped comparison. Its
coefficient payload rose from 3988 to 4001.5 MiB. The 120 MiB saving
belongs to the separate same-return mixed configuration.
[Batch 016 decision](../decisions/batch-016.md) ·
[Batch 017 review](batch-017-independent.md)

## Restriction and actual access

The full-ring diagnostic binds each access to the loaded material
pointer and records Q and P before the work. An ordinary native
call emits its requested level before clamping and an internal lazy
record for the executed product. The replay checks all requests
against the available dimensions and uses the actual product
records when computing maxima. DFT hooks identify each factor and
the conjugation and repacking paths. Mollu's grouped and aggregate
paths log their own consumers. The overlay build runs separately
from timing and records the original and instrumented source hashes.
[Pinned backend](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) ·
[Untimed diagnostic](../../experiments/audit_native_consumers.py)

All five diagnostic workers used native-24129 at StC factor 1
at Q5/P0 in each of the two cycles. The diagnostic compared
2,752,512 retained uint64 coordinates after serialization and reload.
The full key used 160,432,128 coefficient bytes and 160,437,872
serialized bytes. The capped allocation used 22,020,096 coefficient
bytes and 22,021,088 serialized bytes. The cap preserves P0 as a
separate coordinate and keeps the parent orientation and Galois
element. The binder rejects both Q4 for this call and a missing row.
The capped workers loaded directories containing only their
declared children, unchanged compatible keys and paired input.
[One-key check and worker](../../experiments/ckks/native_consumer_audit_test.go) ·
[Full-ring diagnostic record](../../benchmarks/batch-018-native-consumer-access.json)

The independent replay reconciles every declared level maximum
with the actual access records for both cycles. All native and mixed
arms reach Q16 with native-15873. The all-grouped diagnostic leaves
that native family in the suffix at Q14 and uses distinct grouped
material for Trace. The relin observations span Q7 through Q14.
For each full/capped family, all diagnostic stage checkpoint hashes
and the observed access order agree across the two cycles. The
runner also compares the serialized StC factor 1 and final outputs
directly, eight comparisons across the two full/capped pairs. The
fresh uninstrumented workers supply the primary allocation and
accuracy measurements when a balanced campaign runs.
[Access replay](../../experiments/replay_consumer_access.py) ·
[Allocation and lineage checks](../../experiments/ckks/minimal_pipeline_keys_test.go)

## Physical footprint and timing disposition

The independent replay confirms these allocations and post-load
heap readings from the single untimed full-ring draw. The heap
values are process measurements after key loading and collection.

| Arm | Coefficient MiB allocated | Serialized key bytes | Post-load heap MiB |
| --- | ---: | ---: | ---: |
| A native | 3988 | 4,181,870,832 | 4200.303 |
| B capped native | 3188 | 3,342,981,504 | 3400.213 |
| C mixed | 3868 | 4,056,035,472 | 4089.797 |
| D capped mixed | 3068 | 3,217,146,144 | 3289.707 |
| All-grouped uncapped diagnostic | 4001 | 4,195,500,784 | 4222.812 |

Each cap saves 767 MiB in native Galois storage and 33 MiB in
relinearization storage. Native-24129 contributes 132 MiB of
that Galois subtotal. Caps reduce serialized bytes by 838,889,328
in either family. Mixed's additional 120 MiB at equal cap policy
amounts to 3.76%. The earlier two-draw Batch 017 peak RSS medians
were 5271.47→4469.15 MiB for native and 5200.16→4400.22 MiB for
mixed. They retain their original observation scope.
[Batch 018 full-ring diagnostic](../../benchmarks/batch-018-native-consumer-access.json) ·
[Batch 017 deployment evidence](../decisions/batch-017.md)

I checked all arm positions and each pairwise precedence count
for the new four-draw order. The bound replay requires the fresh
fixture namespace, four independent draw IDs, the actual worker
and manifest order, and the expected process and artifact receipts.
The reservation deadline passed without a confirmed window.
Herdr recorded an active Prune pane and the host samples include
its horizon process and a Chrome renderer above threshold.
The prepared source is `fccf50de871caf65fa8cdaf5afefa53d1cd1f121`.
The series has zero started attempts. The planned B/A, D/C,
C/A, and D/B paired timing statistics and the primary D/B latency
target are unresolved. There are no new process RSS medians for
the balanced design.
[Preregistered campaign](../batches/018-balanced-key-prefix.md) ·
[Availability receipt](../../benchmarks/batch-018-cpu-availability.json) ·
[Bound campaign replay](../../experiments/key_prefix_oracle.py)

## Compatible demands and formal scope

The independent enumerator takes the union of actual consumer
records from each of four archived same-return key draws. Family
membership checks ring degree, secrets within the draw, ordered Q
and P, representation, row layout and realized full material digest.
Each capped child has its own digest and points to the parent. The
enumerator expands demands into sets of active indices and counts
rows and coefficients in the retained closure. For Lean, the
adapter instead supplies raw demand pairs and per-family byte
curves. Lean computes maxima and selects a minimum using the
existing complete schedule enumeration. The results agree on all
35 family counts and all 128 schedule byte totals. The new
untimed diagnostic's native, grouped and mixed inventories give
the same demand vectors and costs for every schedule using a
fresh independent draw.
[Independent enumerator](../../experiments/consumer_demand_oracle.py) ·
[Catalog](../../benchmarks/batch-018-consumer-demand-oracle.json)

The verified model encodes unused as count zero. Pointwise maximum
is the least sufficient cap, and minimizes the sum of monotone
family costs over feasible restrictions of the same inventory.
The finite selector then minimizes those costs among eligible
schedules. The replay checks finite monotone byte curves and their
supported bounds. The existing fixed-level arithmetic theorem
compares realized coefficients with the same active digits, P0
lift and inverse on both paths. The Go allocation and consumer
checks provide executable correspondence for this profile.
[Frozen demand specification](../batches/018-consumer-demand-spec.md) ·
[Lean demand theorem and selector](../../Mollu/ConsumerDemand.lean) ·
[Native prefix arithmetic theorem](../../Mollu/NativeKeyPrefix.lean)

Reusing native-15873 for Trace upgrades its suffix cap from Q14
at 120 MiB to Q16 at 153 MiB. Grouping that step instead retains
the 120 MiB native suffix family and adds a 133 MiB grouped key.
Native's first-step saving is 100 MiB after the upgrade. The
coefficient endpoints for the fixed catalog are 3188 MiB for
capped native, 3068 MiB for capped mixed and 3168 MiB for capped
all-grouped. The unique minimizing label is `0111111`, using
grouped at steps 1–6. Even that minimum misses the 10% threshold
against capped native. The all-grouped cap remains modeled.
[Endpoint bytes and upgrade](../../benchmarks/batch-018-consumer-demand-oracle.json)

The project retains the open obligations for joint evaluation-key
security, uniform decoded complex precision, and full backend
refinement. Capping is deterministic postprocessing of the
corresponding full expanded key. Any security argument for that
postprocessing presupposes security of the compatible full
transcript in the relevant game. Joo et al. describe level-specific
rotation keysets. Hwang, Seo, and Song vary the gadget decomposition
with level. The Batch 018 contribution concerns the exact
consumer-closed inventory and checked implementation on this
profile and retains the existing grouping and parameter choices.
[Grouping and parameter-selection literature](../literature/rns-joint-planning.md) ·
[Level-specific keysets](https://doi.org/10.3390/s25144320) ·
[Level-aware decomposition](https://eprint.iacr.org/2023/1328)

## Reproduction

```sh
source tools/lean-env.sh
python3 -m experiments.consumer_demand_oracle --lean-input > .check/b018-planner-input.json
lake env lean --run experiments/ReferenceConsumerDemand.lean .check/b018-planner-input.json \
  > .check/b018-planner-replay.json
python3 -m experiments.consumer_demand_oracle --lean-output .check/b018-planner-replay.json \
  --access benchmarks/batch-018-native-consumer-access.json \
  | diff - benchmarks/batch-018-consumer-demand-oracle.json
python3 -m experiments.replay_consumer_access
```

The balanced execution, when reserved, is replayed with
`python3 -m experiments.key_prefix_oracle --balanced --deployment "$bundle/campaign.json" --window "$bundle/observer.json"`.
I also checked that altered over-cap demand, a missing checkpoint,
and a changed Lean maximum are rejected on disposable copies.
