# Mollu Batches 010–013

Baseline `d9269d67f6cf5e9aab750b5476efd314dc5efcd9` had a clean,
synchronized main. The macOS hosted job failed at Lean installation with
HTTP 618 and GitHub cancelled the Linux job. This round used an Apple
M1 Max on macOS 27.2.1 build 26B131, Go 1.25.2, Lattigo v6.2.0, Python
3.12.10 and pinned Lean 4.29.1. Local verification is recorded separately.
The evidence below includes paired measurements, single-run diagnostics,
exact finite results and abstract Lean bounds.
[Baseline workflow](https://github.com/RandomAccessMachines/mollu/actions/runs/46715346391)

## Batch 010

The old index expression produced the same contiguous-then-indexed order in
every archived two-candidate trial. The corrected permutation/reverse
schedule produces exactly three AB and three BA trials per key in the
two-35 comparison. In the larger ablation it balances pairwise
precedence. Exact ciphertext and coefficient controls and finite complex
error gates run before timing. The run records the order and public seed
derivation for each key and ciphertext. The two-35 confirmatory campaign
used one host and fixed duration with no competing large jobs.
[Frozen protocol and seeds](../batches/010-benchmark-protocol.md) · [Independent reproduction](../reviews/batches-010-012.md#batch-010)

| Same-P comparison | Paired trials / key draws | Marginal medians, first → second | Median paired second/first and IQR |
| --- | ---: | ---: | --- |
| Two-35 contiguous → indexed | 24 / 4 | 158.460 → 151.363 ms | 0.949, 0.935–0.964 |
| Two-42 singleton → greedy | 8 / 2 | 174.661 → 147.865 ms | 0.844, 0.826–0.848 |
| Two-37 singleton → greedy | 8 / 2 | 176.505 → 149.623 ms | 0.850, 0.841–0.865 |

Indexed won 24 of 24 pairs. Its median paired difference was −8.105 ms
with IQR −10.444 to −5.548 ms. Matched exact division and division-free
lifting under the same transform schedule favored exact division in
all eight pairs at each of the two ablated bases. The observed single-switch
limb traces on the degree-32768 Q17/P2 ring matched the static 355 → 338 →
304 counts. They count per-limb transforms at the actual kernel call sites.
All observed slot errors and coefficient bounds are in the raw files.
[Two-35 raw](../../benchmarks/batch-010-prefix35-confirmatory-m1-max.json) · [Ablation raw](../../benchmarks/batch-010-prefix-ablation-m1-max.json) · [Paired summaries](../../benchmarks/batch-010-prefix-paired-summary.json)

At full prefix the two-35 layout drops from 15 to 14 active rows
(149,422,080 to 139,460,608 bytes). Both cases share the same 179,306,496
coefficient bytes. Their 179,312,544 serialized row bytes include the
polynomial format and omit a container for the union. Each prepared
switch's scratch consists of 23,855,104 coefficient bytes, exclusive of
input and output. Process peak RSS was 580,435,968 bytes across the full
primary campaign. These values do not measure deployment resident key
memory per candidate. The earlier digit proxy reduction applies to
another two-42/two-37 layout comparison at the top level. The new two-35
indexed layout itself has a larger digit bound and more rows at some
shorter prefixes. The benchmark continues to model those tradeoffs.

Reproduce the primary and ablation from the pinned environment.
The measured kernel and protocol first landed in local commit `80d510c`.

~~~sh
cd experiments/ckks
GOMAXPROCS=2 MOLLU_GROUPED_PREFIX_AUX35=1 MOLLU_GROUPED_PREFIX_KEYSETS=4 \
  MOLLU_GROUPED_PREFIX_REPS=6 MOLLU_GROUPED_PREFIX_REPORT=/tmp/mollu-prefix35.json \
  go test -p=2 -timeout=8m -run '^TestGroupedPrefixCampaign$' -count=1 -v .
GOMAXPROCS=2 MOLLU_GROUPED_PREFIX_KEYSETS=2 MOLLU_GROUPED_PREFIX_REPS=4 \
  MOLLU_GROUPED_PREFIX_REPORT=/tmp/mollu-prefix-ablation.json \
  go test -p=2 -timeout=8m -run '^TestGroupedPrefixCampaign$' -count=1 -v .
~~~

## Batch 011

Keep $P_0=72057594038321153$ and test $P_1=269221889,17367041,786433$.
All prime and NTT constraints pass for the actual ring. Small degree tests
check exact-division reference agreement at every prefix. The isolated
full-degree switches and the sparse bootstrap bridge have different
inputs and contracts. A stock dense-to-sparse switch uses only $Q_0,P_0$.
The sparse-to-dense return uses full Q and the full selected P basis. An
exact repeated-digit identity permits preaggregating the same published
return rows. It gives the same QP accumulator and lowering on the
recorded inputs. Generic Trace uses distinct rotating masks.
[Bridge and rounding derivation](../constructions/asymmetric-refresh.md) · [Isolated switches](../../benchmarks/batch-011-asymmetric-isolated-m1-max.json) · [Exact prime/row ledger](../../benchmarks/batch-011-key-transcript.json)

At degree 32768 with 128 complex slots, all stock asymmetric paths first
showed large coefficient residuals at generic Trace. Their maximum
complex errors after refresh and projection were 1.65, 24.02 and
$2.18\cdot10^7$ at requested tolerance $2\cdot10^{-4}$. All three
hybrids generated their grouped return independently and used one-56
Trace, CtS, EvalMod, StC and the same two-diagonal projection. Their
projected complex errors were below $7.9\cdot10^{-7}$, with two usable
levels remaining at scale $2^{31}$. The strict recheck reproduced all
classifications under fresh draws. Its worst passing hybrid projection
had absolute error $9.39\cdot10^{-7}$, RMS $2.88\cdot10^{-7}$ and relative
error $1.33\cdot10^{-5}$ over 66 slots with target magnitude at least 0.05.
The same recheck ran the isolated degree-32768 switches for all three
asymmetric bases. Their worst incremental coefficient error was 162,
their worst absolute complex error was $2.42\cdot10^{-7}$, and the exact
reference agreed for every measured ciphertext. A separately generated
two-cycle fixture with the smallest P passed the same output contract.
Its second projected error was $7.71\cdot10^{-7}$ versus
$9.61\cdot10^{-7}$ on native one-56, both against $A(A(x))$. These are
sampled correctness results on public projection fixtures at 128 packed
slots, with independent key and encryption draws of the same public shape. The precision-
normalized deployment timing comparison remains open.
[Initial staged run](../../benchmarks/batch-011-asymmetric-refresh.json) · [Strict recheck](../../benchmarks/batch-011-asymmetric-refresh-strict-m1-max.json) · [Two-cycle raw](../../benchmarks/batch-011-asymmetric-refresh-replay.json)

The initial native whole-pipeline diagnostic sum including the projection
was 4.18 s for the passing one-56 control. The failing paths measured
2.49–2.54 s. The instrumented hybrid suffix sums were 2.65–2.83 s and
exclude grouped return and Trace. These pilots use single stage timings
and different key bases. Complete deployment latency and peak resident
key memory remain open. The whole diagnostic process peaked at
5,420,384,256 bytes. The native one-56 bank serialized to 4,493,309,277
bytes and each stock two-P bank to 2,511,429,405 bytes. The hybrid adds a
139,460,608-byte grouped row payload and changes the exposed return
distribution. The exact deployment-population counts and different
measurement units are in the transcript review.
[Independent audit](../reviews/batches-010-012.md#batch-011--asymmetric-refresh)

Lean replays new empirical data. The only passing all-native catalog
entry is one-56. The one-56 suffix pilot picks one of four compatible
suffix observations using declared single-sample costs. The choice is a
replay of input evidence. A requirement of three levels after projection
is infeasible. The certified catalog remains empty.
[Planner replay](../../benchmarks/batch-011-precision-replay.json)

All-native, grouped-return and KLSS deployment paths have different
cryptographic parameters and exposed key dependencies. The ordinary
low sparse bridge is within the previously documented external table
screen. No local estimator or reduction covers the joint dense and
sparse game. The pinned KLSS stock correctness test passed on its own
parameters, with no timing compared to Mollu. A usable equivalent GL
rectangular attention and cache comparison still needs a local build,
an agreed phase/output layout, conversion and refresh. TFHEpp provides
a pinned source CPU starting point.
[Transcript, pinned baselines and exact decomposition](../literature/bridge-and-decomposition.md)

Initial execution change `e61c557` and repeated replay `4549121` are
local commits. Fixed public signal shapes are generated in Go. Lattigo
fresh key and encryption draws use system entropy with a realized key
and ciphertext shared across arms, so exact numeric errors vary on replay.
The [construction reproduction section](../constructions/asymmetric-refresh.md#reproduction)
gives the full, small and two-cycle commands.

## Batch 012

Scalar renormalization after auxiliary drop can amplify a unit residual,
even when every inverse representative is allowed. Centered component
lowering is a different algebraic transformation. It preserves a
same-direction phase under the source and target interface of the
original row. The tested bridge directions have different targets and
cannot substitute for one another. The fixed-linear cross-partition
digit reuse failed at A=3, B=5, complement modulus 7. Exact centered
carry reconstruction and common-digit caching survive, subject to
buffer and traffic costs.
[Scalar lower bound and checks](../constructions/cross-basis-normalization.md) · [Independent carry checks](../literature/bridge-and-decomposition.md)

For exact recovery of the opposite branch over the full phase domain, a
label needs at least one entire branch's worth of residue coordinates
when $2u$ is a unit. This holds over composite moduli. Even nominal
plaintexts do not suffice: with $Q=697$ the recorded unit odd error
collides under the retained branch while changing the opposite result.
The exact restricted-domain criterion and energy proof through the
explicit negacyclic fold are in the Lean source. The Mathlib quotient,
approximate average error, and security are distinct obligations.
Commit `448a19d`, no RNG in the counterexample.
[Formal scope and commands](../constructions/branch-recovery.md) · [Exact artifact](../../benchmarks/batch-012-branch-recovery.json)

Existing Pareto pruning applies to its fixed additive trace model. A
past-size rule loses a better completion when competing states expose
different key identities. The exact union example starts at one versus
two rows and finishes at four versus three. Planner extensions must
preserve continuation state or establish a separate simulation argument.

## Batch 013

The generalized secret basis tied or lost against the lazy baselines
with algebraic rewriting on the two tested graphs. The retained evidence
is an exact finite oracle and a sharper experimental standard for the
next fan-out graph. Shared-error tracking remained informative through a
reused nonlinear encrypted parent. The contrast matches the level-dropped
input coefficients and metadata, and the deterministic Lean bound states
the local error assumptions. A direct contrast matches the mathematical
bound when only that output is needed. No cheaper mode was certified.
[Models and commands](../constructions/secret-basis-and-shared-error.md) · [Generalized support and key IDs](../../benchmarks/batch-013-secret-basis.json) · [Shared error raw](../../benchmarks/batch-013-shared-error-m1-max.json)

Prune FHE's Herdr-delegated study is recorded separately in local
`18ebc922ecb43663ebfd9c8e67e927c58a7a68a3`. The toy GQA worker and the
lead rerun obtained equivalent compatible outputs at the same schedule and
observed precision, and a concrete cross-position RoPE counterexample.
Identity remains the default. FPTQuant is the direct prior art for the
folded transform. [Prune FHE agenda](https://github.com/RandomAccessMachines/prune-fhe/blob/main/research/agenda.md)

## Evidence and correspondence

| Claim | Strongest established evidence | Remaining link |
| --- | --- | --- |
| Prefix row dominance, additive Pareto coverage | Lean, fixed cap/order and identical completion model | Runtime state with key identities and live decompositions |
| Centered CRT lifting and lowering | Midpoint/phase fixtures, optimized vs exact-division Go outputs across prefixes | Refinement from Go limb arrays to Lean and verified all-library rounding |
| Sparse return preaggregation | Distributivity and complete QP accumulator agreement before independent exact lowering | Performance at the exact same native transcript and full generic grouped Trace |
| Single-branch capacity and square-coefficient energy | Lean with explicit representation, exact composite witness | Generic quotient implementation and actual probabilistic CKKS distribution |
| Correlated real contrast | Deterministic Lean bound and encrypted shared-square sample | Uniform operation-local contracts, complex and larger-graph certificates |
| Security/precision comparison | Key transcript, independent scoping, sampled error | Comparable dense fixed-weight estimates and joint related-key/circular reductions |

## Decision

Advance exact grouped Trace under the smallest working hybrid basis.
It changes the first localized failure while holding the remainder of the
circuit fixed. Keep the late-stage one-56 reference and its known exact
preaggregation control. The [continuation state](../continuation.md) records
the next tests. The [research agenda](../agenda.md) carries the other
representation and precision directions.
