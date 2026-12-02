# Independent review of Batch 016

## Baseline and reproduced provenance defect

At `8a9990c65c358e5c390dba471888031e84dbf271`, I ran the archived
`batch-015-pipeline-build-overlap-m1-max.json` with `--window` pointing
to a synthetic UTC window from 00:00 to 00:10 on January 1, 2020. The
window had a two-second declared cadence, one check, exit zero and an
empty conflict list. The original replay exited successfully and
emitted an accepted measurement window of 600 seconds. The supplied
process check had no execution relationship to those samples. Its
obsolete timestamp and one-check cadence were both accepted.

The repaired replay keeps the historical diagnostic summary
byte-identical. It sends full report paths and the observer path to
the versioned execution validator before applying performance
thresholds. An unbound report can yield descriptive statistics with
ineligible timing and unevaluated targets. The regression reproduces
the stale record against the actual archived campaign and requires
a failure from the provenance validator. [Independent replay](../../experiments/replay_batch015_review.py) · [Regression](../../experiments/test_batch016_review.py) · [Historical diagnostics](../../benchmarks/batch-015-pipeline-diagnostic-review.json)

## Key closure and schedule model

I derived the suffix rotation dependencies independently from the
three pinned DFT and projection consumers. There are 19 native
Galois dependencies in the suffix and seven unique Galois identifiers
in Trace. Their intersection is exactly 15873. This Galois key
serves the standard repacking rotate and one StC consumer at their
original levels. It has a full Q prefix and the single P0 limb in
storage, so it can also serve the first native Trace rotation at
level 16 from that same identity. Each other native Trace step
requires adding a distinct full-prefix key to that union. An exact
grouped key shares the Galois identifier and secret orientation
but differs in its two-P full basis, gadget rows and format.

Write $b$ for the grouped choice at the shared step and $k$ for the
number of grouped choices among the other six. The exact coefficient
payload with the common P0 return is $(3988-20k+133b)$ MiB.
The asymmetric return adds 0.5 MiB. With 359 native and 304 exact
grouped limb transforms per step, the modeled Trace work is
$2513-55(k+b)$ transforms. The two-axis coefficient/work frontier
is the mixed schedule with only the first step native and the
all-grouped schedule. The all-native schedule has a separate
minimum for explicit grouped-switch scratch. The formula models
coefficient arrays and limb transforms separately from runtime,
post-load allocator heap and process RSS.

| Schedule and return basis | Coefficient MiB | Serialized bytes |
| --- | ---: | ---: |
| Native Trace, P0 | 3988 | 4181870832 |
| All-grouped Trace, P0P1 | 4001.5 | 4196025088 |
| All-grouped Trace, P0 | 4001 | 4195500784 |
| Mixed Trace, P0P1 | 3868.5 | 4056559776 |
| Mixed Trace, P0 | 3868 | 4056035472 |

The first two rows match every archived full-ring receipt in the
second diagnostic run. The remaining rows are full-ring predictions
in the pinned formats. Two QP polynomials contribute 32 plus
16 times the total limb count in row headers. A native gadget
adds 16 global bytes and 16 bytes per row. A native Galois key
adds another 16 bytes for its Galois element and ring descriptor.
These counts give the predicted 133 MiB reduction from grouped to
mixed Trace at fixed return basis. The best P0 schedule saves 120
MiB from native, about 3.01%. Every assignment with the frozen
Q prefixes exceeds the 3,589.2 MiB payload threshold for a 10%
reduction. [Key group cap and suffix inputs](../../experiments/replay_batch015_review.py) · [Archived full-ring receipts](../../benchmarks/batch-015-pipeline-build-overlap-m1-max.json)

The three-arm replay checks the exact required key identities, row
formats and serialized sizes before checking each common material
digest. The mixed manifest adds the first Trace consumer to the
same native-15873 entry, and excludes its distinct grouped key.
In the one-P design there are 22 shared identities between the
native arm and each candidate. These comprise 19 suffix Galois
keys, the low bridge, the relin key and the exact same realized
return. All 28 mixed keys must match compatible material in the
all-grouped arm. The two-P fallback instead checks common return
bytes for the two candidates independently of the native arm.

The preregistered [ABC, CBA, BCA, ACB] order balances the earlier arm
for every pair twice each. Positions are A=(2,0,2) and B=C=(1,2,1).
The native arm runs first or third. These are four key draws with two
within-key observations per draw. The replay applies 5% to the
median of individual paired ratios and requires improvement in each
key draw. The 10% target uses key payload and also requires both
post-load heap and peak RSS to decline.

## Statement review

I reviewed the frozen statements in `9b6125b` and separately
approved the additive CRT handoff theorem in `d05cc59`.
The seven Galois elements and the inverse-128 scaling agree with
the pinned Lattigo Trace loop and the exact grouped loop. Each
rotation adds to the same unrotated input. A local error is an
explicit assumption on the chosen ciphertext execution. The
theorem treats switch noise as part of the realized local contract.
Its operator adds the signed permutation to the original phase.
A perturbation injected after the first step is acted on by all
six remaining additions. The elementary worst-case coefficient
norm factor is 64, attained by a constant-polynomial perturbation
with no modular wrap. Phase equality can be tested separately from
that bound and from projected complex accuracy.
[Statement freeze](../batches/016-trace-theorems.md) · [Pinned native operations](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/inner_sum.go) · [Local phase diagnostic](../../experiments/ckks/controlled_trace_test.go)

The selected exact grouped switch uses `prefixDivisionKeepQ`,
which dispatches to `centeredPair.lift`. The aggregate exact return
also uses that lift. Strict centering for odd positive P matches
its two-word midpoint branch. The added CRT handoff uses consistent
canonical residues, a modular inverse and coprimality to identify
these limbs with one integer accumulator coefficient. Together
with exact divisibility, that supplies the remainder hypotheses
of the earlier lowering theorem. Canonical INTT limbs, the limb
arithmetic and Montgomery constants remain representation premises
and targets for differential checks. Native centering keeps its
separate boundary convention.

The accepted implementation in `e9530c8` uses the existing local
`TraceExact.propagate_step` to expand the difference into the
propagated entering difference and local residuals. The finite
selector filters its actual exhaustive list before invoking
`List.argmin`, with supplied byte counts over distinct identities.
The Lean reference checks the mixed minimum 3868 MiB, strict
centered representatives around the odd midpoint and 64-bit
boundaries, and a wrapped integer phase whose selected residues
satisfy the earlier division premises.

The differential Go test takes 11 constructed integer inputs on
two components, 17 Q limbs and two P bases. It compares 748 observed
lift residues and 748 exact lowered quotients to independently
shifted Euclidean remainder and integer division. High-word
reduction preserves the desired modulus residue since subtracting
a multiple of the target limb from that word changes the represented
integer by a multiple of the same limb. The reduced high word is
also below the divisor as required by `bits.Div64`. The test's
one-P case uses the exact implementation. Native representative
behavior has its separate evidence.
[Lean proofs](../../Mollu/TraceSchedule.lean) · [Lean witness](../../experiments/ReferenceTraceSchedule.lean) · [Go differential check](../../experiments/ckks/trace_schedule_centering_test.go)

## Claim boundary

The schedule depends only on public fixed key-consumer structure.
The comparison changes the released evaluation-key transcript. The
mixed arm drops one grouped related-key item, and the shared-return
experiment keeps the realized low/sparse/dense relationship and
return material identical within a key block. Sampled ciphertext
accuracy, exact key receipts and structural enumeration cover the
measured execution and its modeled inventory. Uniform precision
and security of the joint exposures remain unresolved.

The study applies known unequal grouping and fixed full-prefix
switching to a workload-specific key-sharing choice. It retains
credit to KLSS for unequal-group CRT gadget structure and to Seo-Min
for shared-prefix grouping and auxiliary basis selection. The
contribution concerns key allocation in this declared workload.
[Prior-art record](../literature.md)

## Implemented mixed path and encrypted receipt

I inspected `9d01874`. The mixed evaluator checks the ordered shared
Q limbs and their primitive roots. It normalizes once and calls the
suffix's native evaluator for the first rotation with its resident key.
The following rotations use the same grouped digit layout and exact
path as the all-grouped arm. The first step reuses the existing
rotation buffer. The mixed worker reads only its manifest. The paired
issuer still serializes the separate first grouped key for the
all-grouped control. That file belongs to the control's inventory.

I replayed the archived N=2048, eight-slot worker receipt with
independent DFT support, consumers, Galois order, full serialized
headers, and same-key checks. The mixed path loads 127 MiB of key
coefficients, versus 134.5 MiB native and 135.3125 MiB all-grouped.
The corresponding serialized sizes are 133,243,728 B, 141,114,288 B
and 141,964,720 B. Peak process RSS for this single fixture was
188.67, 192.94 and 196.92 MiB respectively. These are small-fixture
memory observations. This receipt carries one independent key draw
and no eligible latency comparison. Both cycles pass the complex
output contract for all configurations. Mixed errors are about
$3.85\times10^{-7}$ and $1.19\times10^{-7}$.

The trusted phase rerun checks the same input and output digests in
both cycles, verifying exact recurrence at every step outside the
worker timers. In the small fixture the first native step's local
centered coefficient norms are 293 and 226. The six later grouped
step norms lie between 32 and 39. I validated the key identities and
necessary scalar norm inequalities independently in Python. Those
inequalities are consistency checks on the recorded norms. The Go
trace rerun observes exact coefficient-array equality. The normalized
incoming residual can be large because the normalization multiplies
by the *modular* inverse of 128. Its centered coefficient norm is
incomparable to a real division by 128 and to the decoded slot error.
[Mixed evaluator and diagnostic](../../experiments/ckks/minimal_pipeline_mixed_test.go) · [Small encrypted receipt](../../benchmarks/batch-016-mixed-seven-step-small-m1-max.json) · [Independent audit output](../../benchmarks/batch-016-independent-receipts.json)

I also checked all 256 schedule rows across the two fixed-return
tables using the independent union and operation formulas, with
source-artifact digest and actual byte-receipt matching. The minimum
payload selection is 0111111 in both tables. The isolated Trace-only
key-read objective favors 1111111. The Batch 014 planner enumerates
digit widths at fixed P under a coefficient budget, so comparing its
old isolated sum with the full union requires this scope change.
[Exact finite output](../../benchmarks/batch-016-trace-schedule-oracle.json) · [Old fixed-basis planner](../../experiments/trace_planning.py)

~~~sh
python3 experiments/replay_batch015_review.py \
  --schedule-oracle benchmarks/batch-016-trace-schedule-oracle.json \
  --small-mixed benchmarks/batch-016-mixed-seven-step-small-m1-max.json \
  | diff - benchmarks/batch-016-independent-receipts.json
~~~

## Eligible frozen confirmation

I audited run `c4460f2c-923a-4628-b921-ee1a5d95130d` against the
actual expected manifest, process log, bytes of the campaign and
observer's recorded child launch. The clean source is `94d72b35`,
which precedes the mixed kernel. Its executable digest starts
`fda0a88e`. The runner PID and parent PID match the observer's
Popen receipt. The 16 worker samples bind to the same execution
and lie inside its recorded interval. The process monitor observed
137 snapshots, a maximum 2.119 s interval between check starts and
277.002 s from launch to exit. The cooperative receipt covered the
execution, and the monitor recorded zero competitors. The process
check supplies sampled evidence within the reservation.
[Launch manifest](../../benchmarks/batch-016-frozen-confirmation/expected.json) · [Observer](../../benchmarks/batch-016-frozen-confirmation/observer.json) · [Process log](../../benchmarks/batch-016-frozen-confirmation/process.log) · [Campaign](../../benchmarks/batch-016-frozen-confirmation/campaign.json)

I recomputed the ratios from integer nanoseconds. The median paired
ratio is 0.9626914741, a 3.731% saving, and the median paired
difference is −311.864 ms. Per-key paired medians are 0.963262,
0.962691, 0.962085 and 0.960620. The grouped arm is faster in all
eight paired observations. The observed speedup misses the frozen
5% target and closes the confirmation. Trace contributes a median
paired stage change of −369.665 ms, while coefficient-to-slot
adds +31.647 ms and the different aggregate return adds +7.260 ms.
Stage medians describe stage deltas. The whole-workload result is
calculated from the two-cycle sample totals.

The one-P native and two-P grouped coefficient receipts are 3,988
and 4,001.5 MiB. Their post-load heaps are about 4,200.29 and
4,223.30 MiB, with peak RSS about 5,270.27 and 5,333.73 MiB.
These distinguish actual key arrays from heap and process memory.
The grouped path misses the memory target. All chained outputs
pass the common metadata and precision contract, with maximum
complex error (1.042\times10^{-6}). The historical diagnostic
windows remain separate from this result. [Eligible replay and dispersion](../../benchmarks/batch-016-frozen-confirmation/review.json)

## Full-ring same-return and mixed campaigns

I independently audited both `mixed-one-p` trials at the exact
archived configuration. Each trial has four fresh key draws, two
timed inputs per draw, and identical realized P0 return bytes across
A, B and C within a draw. The hash, format, payload, destination
secret relation, level and basis checks agree. The two-P return
fallback was unnecessary for this sampled contract. All three
paths returned both chained projections at the requested output
shape, with worst complex error across the two trials
$1.133\times10^{-6}$.

Both launches used the same clean prepared executable
`67b13721c421cae6a3e8b0f18dcecc02dd709a733af562c6da43f2a296181462`.
The first complete trial `c75bd574` passed the execution-binding
audit and supplied 196 parseable checks with a 2.118 s maximum
start gap. A Chrome renderer at 97.9% CPU appears at observation
107. Retry `4d761803` passed the same binding checks, with 195
observations and a 2.119 s maximum start gap. Two observations
registered Core Spotlight at 158.3% and 124.9% CPU. The observer
excludes both trials from timing. The bounded retry policy closed
the series after the second operational exclusion.
[First observer](../../benchmarks/batch-016-mixed-one-p-interference/observer.json) · [Retry observer](../../benchmarks/batch-016-mixed-one-p-retry-interference/observer.json)

| Full-ring Trace | Loaded coefficients MiB, both | Serialized bytes, both | Post-load heap MiB, retry median | Peak worker RSS MiB, retry median |
| --- | ---: | ---: | ---: | ---: |
| Native | 3988 | 4181870832 | 4200.290 | 5270.664 |
| All grouped | 4001 | 4195500784 | 4222.799 | 5332.703 |
| Mixed | 3868 | 4056035472 | 4089.784 | 5201.898 |

The receipts verify the predicted 120 MiB reduction from native.
The mixed trial's observed heap and RSS medians are lower in both
campaigns. This is a scoped memory saving of about 3.01% of key
coefficients. The exact payload alone leaves the frozen 10% target
out of reach. The process RSS records setup, warmup and timed
evaluations for each child, with grouped buffers and pools included
as used.

For the traced input in both cycles, I confirmed that each phase
diagnostic points to the isolated worker's actual chained output
hashes. In the retry the native-first local coefficient norms were
1002 and 1026. The later grouped local norms ranged from 141 to
176. The recorded errors satisfy the necessary scalar inequalities
at all seven steps. This is observation under the chosen key draw
and phase inputs. A uniform complex certificate remains open.
[First diagnostic replay](../../benchmarks/batch-016-mixed-one-p-interference/review.json) · [Retry diagnostic replay](../../benchmarks/batch-016-mixed-one-p-retry-interference/review.json)

The bound diagnostic replayer retains the ratios, absolute
differences, stage deltas and memory observations. Its exclusion
mode revalidates the exact artifact hash and requires a disqualified
window, with both target scores left unevaluated. The eligible
frozen comparison remains the only admitted timing comparison.
The old Batch 015 diagnostics remain separate.
