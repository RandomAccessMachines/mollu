# Batch 016 decisions

The frozen Batch 015 comparison is closed. Its eligible run measured
a 3.73% median paired latency reduction for the asymmetric all-grouped
arm. It missed both frozen targets. The same-return follow-up
establishes a measured 120 MiB key-payload saving for mixed Trace and
sampled two-cycle correctness at full ring size. Both mixed timing
windows had sampled interference. The full-prefix catalog rules out
the 10% coefficient-payload target for this schedule family.
[Protocol](../batches/016-cpu-protocol.md) ·
[Independent review](../reviews/batch-016-independent.md)

## Baseline and evidence binding

Mollu began clean at `8a9990c65c358e5c390dba471888031e84dbf271`
with passing hosted macOS and Ubuntu checks for that exact head.
Prune had advanced to clean `bb1a708`. Its sources remained read-only.
The prior two diagnostic campaigns used `5e477b6`. Their timing ratios
remain diagnostic. The lab reproduced the unrelated 2020 window
acceptance on the old replay and rejected it on the repaired schema.
[Baseline hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/46777483552) ·
[Regression and protocol](../batches/016-provenance.md)

Each new attempt has a fresh UUID, a prepared source and binary SHA-256
and an expected launch manifest. It binds the real parent and runner
processes, the exact command and environment, process observations,
every sample's timestamps and the completed result hash. Go records
sample wall-clock endpoints from the two existing timer boundaries.
The conversion of timestamps and allocation of the receipt are
outside the online and allocation spans. The frozen binary compiles
`94d72b35d15287a43c151d643ab220252ca21797`, which contains the
binding instrumentation and the original numerical kernels. The
follow-up compiles `45b0be77fb1dc6160709369547cb9c79296d18ba`.
[Versioned frozen bundle](../../benchmarks/batch-016-frozen-confirmation/expected.json)

Herdr coordinated cooperative windows with the Prune workspace.
The Prune acknowledgment covered its responding session. Mollu held
its own agents and checked host processes before launch. The observer
then sampled host ps every two seconds with a five-second maximum
observation gap. It tracks out-of-tree test binaries, substantial
known build and verification processes, busy Python/Sage processes
and any other process at 85% CPU or more. Sampled observations
supplement the reservation and permit unseen activity between reads.
[Observer and decision rules](../batches/016-provenance.md)

| Started attempt | Bound worker samples | Observer checks | Largest gap | Execution, numerical, provenance | Reservation and observations | Timing eligibility |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Frozen `c4460f2c` | 16 | 137 | 2.119 s | Complete, pass, pass | Covered, none sampled | Eligible |
| Same return `c75bd574` | 24 | 196 | 2.118 s | Complete, pass, pass | Covered, Chrome renderer at 97.9% | Ineligible |
| Same return retry `4d761803` | 24 | 195 | 2.119 s | Complete, pass, pass | Covered, Spotlight at 158.3% and 124.9% | Ineligible |

This uses three started attempts total. The frozen experiment ended
on its first eligible run. The follow-up replacement was allowed by
the observed interference alone. It used the same prepared executable,
order, fixtures and fresh key draws. Both follow-up bundles preserve
the actual exclusion records. [Frozen observer](../../benchmarks/batch-016-frozen-confirmation/observer.json) ·
[First mixed observer](../../benchmarks/batch-016-mixed-one-p-interference/observer.json) ·
[Retry observer](../../benchmarks/batch-016-mixed-one-p-retry-interference/observer.json)

## Eligible frozen comparison

The host was an Apple M1 Max with 64 GiB under macOS 27.2.1 build
26B131. The runner used Go 1.25.2, Lattigo v6.2.0, GOMAXPROCS=2,
GOMEMLIMIT=6800MiB and the effective default GOGC=100. The
frozen N=32768, 128-slot waveform IDs, four fresh independent keys,
two paired inputs per key, AB/BA order and warmup are unchanged.
The whole-cycle timer covers both copies, level drops, refreshes
and projections. The issuer, allocation reads and wall receipt
conversion, serialization and trusted checking are outside the
online span.

All eight pairs favor all-grouped. Its paired ratio median is
0.962691, IQR 0.961389–0.963841, and range 0.957563–0.965175.
The paired difference median is −311.86 ms, IQR −322.90 to
−303.63 ms, and range −356.50 to −291.58 ms. Ratios by draw are
0.963262, 0.962691, 0.962085 and 0.960620. When native led the
median was 0.963262. When grouped led it was 0.962691. These are
descriptive statistics over two observations per key and four
independent key draws. Per-arm online medians are 8.373 and
8.051 s. The 5% target is missed even with improvement in every
key block.

Trace contributes a −369.67 ms median paired stage difference.
CtS and return contribute +31.65 and +7.26 ms respectively.
Stage medians describe the profile. The paired whole cycle controls
the decision. Coefficient payload is 3988 versus 4001.5 MiB.
Median post-load heaps are 4200.29 and 4223.30 MiB. Median process
RSS peaks are 5270.27 and 5333.73 MiB. The material memory target
is missed. The two-cycle complex maxima are below 1.042e−6.
[All eligible distributions, errors and stage metrics](../../benchmarks/batch-016-frozen-confirmation/review.json)

## Same-return comparison and mixed phase

Within every follow-up key draw, all three arms load the identical
P0 return row, verified by actual serialized SHA-256, full Q/P levels,
decomposition, orientation, and source and target identity. The
low bridge and compatible suffix material are shared. The actual
second input is each worker's first projected output. C uses the
native suffix key for Trace step zero and excludes the grouped
counterpart from its deployment manifest and load. The issuer's
shared research directory also holds B's separate key because B
consumes it. The claim covers the bytes loaded and serialized for C's
deployment and its key union.

| Arm | Predicted coefficient MiB | Loaded coefficient MiB | Serialized key bytes | Post-load heap MiB | Peak RSS MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| A native | 3988 | 3988 | 4,181,870,832 | 4200.290 | 5270.664 |
| B all grouped | 4001 | 4001 | 4,195,500,784 | 4222.799 | 5332.703 |
| C mixed | 3868 | 3868 | 4,056,035,472 | 4089.784 | 5201.898 |

Heap and RSS are observed medians from the retry. The first
follow-up also measured lower C heap and peak RSS, with a
70.90 MiB lower RSS versus A. The retry's RSS difference is
68.77 MiB. Both agree with the predicted loaded payload exactly.
Peak includes setup, allocations, warmup and online work. C has
the shared 22.25 MiB return scratch, the same 48.25 MiB explicit
grouped Trace scratch as B, and existing native evaluator pools.
First and retry dispositions use their own measurement windows.

Across both runs every arm passes both cycles under the frozen
metadata and precision gate. Maximum absolute complex error is
below 1.133e−6. In the retry the max absolute error by cycle for
A is (8.523e−7, 8.280e−7), for B is (7.832e−7, 8.680e−7), and
for C is (8.550e−7, 8.988e−7). Median RMS for C is
(3.103e−7, 3.246e−7), and max imaginary is (6.919e−7, 7.059e−7).
All errors for both cycles and all arms are in the replay.
The same-return comparison survives sampled correctness, so the
two-P fallback stays at small-fixture scope.

In the retry's trusted mixed replay, input, bridge and return
coefficient residual norms are (14, 6, 1559) and (184, 7, 1453)
for the two cycles, with input and bridge at Q0. First Trace local
norms are 1002 and 1026, and the six subsequent grouped local
norms are between 141 and 176. The final Trace-only norms are
47458 and 43997. The code checks every modular recurrence and
reproduces the isolated worker's projection hashes. These
per-run residuals and uniform coefficient envelopes have different
scopes.

A/B, B/C and A/C are separately replayable in each window.
The retry median diagnostic ratios are 0.955573 B/A,
1.007067 C/B and 0.961021 C/A, with paired differences
−373.98, +56.86 and −328.27 ms. The respective IQRs are
0.955168–0.957381, 1.001299–1.009200 and 0.956852–0.966719.
The retry C/B Trace stage difference is +54.34 ms. The first
window also gives the same direction. These values are excluded
from timing targets because each observer recorded interference.
The observed key count savings and numerical passes stand
separately. Shared return comparisons are within each key block.
[First follow-up review](../../benchmarks/batch-016-mixed-one-p-interference/review.json) ·
[Retry review by draw, order, phase, and stage](../../benchmarks/batch-016-mixed-one-p-retry-interference/review.json)

## Claim ledger

| Claim | Disposition |
| --- | --- |
| Exact phase and CRT centering | Lean proves conditional signed Trace composition, finite union selection, canonical CRT bounds and the integer lowering handoff. |
| Word and RNS implementation | Independent exact integer reference compared 748 actual centered lifts and 748 exact quotients across both auxiliary bases. The one-P comparison exercises the exact lowering path. |
| Full-prefix planner | The exhaustive 128 choices per return basis agree with the compatible-resident marginal planner. The isolated Trace-only minimum chooses all grouped and misses the resident optimum. |
| Same return and mixed accuracy | All full-ring paired outputs pass sampled correctness. Both actual observed mixed banks save 120 MiB versus native. |
| Practical targets | Both frozen targets missed. The mixed timing gate is ineligible in both windows. The full-prefix oracle independently rules out the 10% payload target. |
| Uniform decoded precision, joint security and Go refinement | Open. The actual released rows and basis exposure are recorded. Existing security qualifications and the empty certified refresh catalog remain in force. |
| Novelty | A workload-specific key residency intervention and verified finite selector over existing arithmetic, with prior-art priority unestablished. |

[Construction and prior art](../constructions/mixed-trace.md) ·
[Formal statements](../batches/016-trace-theorems.md) ·
[Exact oracle](../../benchmarks/batch-016-trace-schedule-oracle.json) ·
[Reproduction and next mechanism](../continuation.md)

[Verification and platform checks](../reviews/batch-016-verification.md)
