# Mollu

Mollu is a Lean 4 laboratory for discovering and falsifying homomorphic computation algorithms. It pairs mathematical specifications with exact finite models and encrypted CPU experiments.

## Batch 001

| Candidate | Result |
| --- | --- |
| Refresh-boundary fusion | Exact cyclic support and rotation bounds in Lean. With 128 complex slots, aligned fusion removed one rescale and reduced suffix rotations from 5 to 4. A support-expanding workload raised rotations from 10 to 22. [Manuscript](research/fusion.md) |
| Matrix-native arithmetic | Ordinary coefficient convolution evaluates multiplicatively for all operands exactly when the matrix secret is central. A separate Lean lemma connects Gentry–Lee’s constant-coefficient contraction to ordinary matrix multiplication. [Manuscript](research/matrix.md) |
| Precision selection | Verified error-envelope composition, guarded feasibility, and least-cost selection for a finite public catalog. [Manuscript](research/precision.md) |
| Evaluation-key masks | Reused masks expose a bounded gadget payload. Lean verifies 17/18 distinguishing success in the specified finite game. [Manuscript](research/shared-mask.md) |
| Public BSGS origins | Rebasing the two rotation groups can use a preexisting key set. On the exact 16-slot example, four rotations and two new keys became three rotations and zero new keys. [Manuscript](research/rebased-bsgs.md) |

The CKKS experiment uses an unestimated reduced-size profile with matched parameters for both paths. Its results cover the local workload. Batch 001 leaves concrete security and executable refinement open. [Candidate registry](research/candidates.json)

## Batches 002–006

| Workstream | Verified or measured outcome |
| --- | --- |
| Refresh and precision | Lean checks periodic quotient fusion and complex error propagation. On the N32768 paired run, partial aligned fusion cut suffix median from 162 to 149 ms and retained an extra level. Full-refresh timing ranges overlapped. Expanding fusion and a shallower EvalMod mode regressed. One auxiliary prime passed the numerical screen with a larger key bank. [Refresh and precision](research/batch-002-refresh.md) |
| Attention and rotations | Actual CKKS rectangular contractions, persistent cache updates, and rebased and arbitrary rotation schedules. Exact graph optimization separates key bytes, levels and switch counts. Equivalent native GL execution remains open. [Attention](research/batch-002-matrix.md) · [Planning](research/batch-002-planner.md) |
| New representations and multiplication | Exact closure and seam obstructions reject two fixed public multiplication models. The projected degree-two switch avoids a source self-switch when the graph permits it, and equals the optimized kept-output fused construction. [Obstructions](research/constructions/feature-closure.md) · [Projected product](research/constructions/projected-product.md) |
| Switching and key memory | Indexed mask replay found a modulus-framing fault, then tested the corrected interface. Prefix-optimal unequal groups use 14 instead of 17 rows. The standalone encrypted RNS prototype passes phase tests with the full Q chain, while native one-56 is faster in the CPU fixture. [Indexed keys](research/constructions/indexed-eval-keys.md) · [RNS groups](research/constructions/rns-partitions.md) |

The [candidate registry](research/candidates.json), [compatibility matrix](research/literature/compatibility.md), [independent review](research/reviews/batch-002-006.md) and [continuation](research/continuation.md) describe the exact security, reproducibility and refinement scope. The current phase results leave full-FHE security and novelty unresolved.

## Batches 007–009

Joint RNS planning now compares fixed-chain grouping and real auxiliary bases using exact error weights, transform counts and live-key payload. Lean verifies Pareto pruning and the composition of frontiers. The model and Go implementation cover all 17 Q prefixes, with a separate exact comparator for nonadjacent pairs. At N=32768, the paired same-basis switch medians fell from 173.729 to 147.175 ms with two 42-bit primes, and from 158.969 to 146.156 ms using indexed pairs with two 35-bit primes. These are standalone kernel results. KLSS and Seo–Min are direct precursors for grouping and auxiliary-modulus selection. [Planning and CPU evidence](research/constructions/joint-rns-planning.md) · [Prior art and security](research/literature/rns-joint-planning.md)

The fundamental track verified that evaluating one branch of a quadratic tower preserves products when a root exists. For the standard even-degree negacyclic branch it established an all-root energy lower bound and found a rotation obstruction. Rotation and relinearization over the indexed RNS kernel also passed separate small tests. Full refresh, the joint key-dependent-message game and backend refinement remain open. [Branch projection](research/constructions/branch-projection.md) · [Current research state](research/continuation.md)

## Batches 010–013

The balanced two-35 switch replay gave a median indexed-to-contiguous latency ratio of 0.949 over 24 pairs sharing the complete key bank. At degree 32768, a grouped sparse-to-dense return followed by native one-prime Trace and the remaining refresh passed the 128-slot output contract, including a two-cycle replay. Stock two-prime refresh first lost precision at Trace. Lean proves a restricted full-phase branch recovery lower bound and a deterministic shared-error contrast bound. The richer secret-basis oracle ties or loses against the rewritten lazy baselines on two small graphs. A normalized deployment comparison, uniform refresh certification, and joint evaluation-key security remain open. [Results and reproduction](research/decisions/batches-010-013.md) · [Verification record](research/reviews/batches-010-013-verification.md) · [Next research](research/continuation.md)

## Batch 014

Controlled Trace on the same pre-Trace ciphertext reproduces identical native and exact nine-row failures, with smaller-digit exact paths passing on every full-ring draw. Fixed 14-row Trace reduced median paired latency by 14.45% against exact singleton at the same basis. One resident return row reduced isolated online latency by 28.08% against optimized lazy accumulation and preserved every matched output. The stage-dependent model yields conditional coefficient tradeoffs, while the best uniform sample already meets the complex projection contract at lower work. [Results and commands](research/decisions/batch-014.md) · [Independent review](research/reviews/batch-014-independent.md)

## Batch 015

Both minimal refresh workers carry their actual encrypted output into
a second refresh and projection, loading one aggregate return row
each. The suffix still requires one native Trace key, which makes the
grouped full-prefix bank 13.5 MiB larger. Two complete encrypted
campaigns pass the output contract. CPU overlap leaves their
performance evidence diagnostic. Lean checks exact integer lowering
under the stated accumulator and remainder assumptions.
[Results and commands](research/decisions/batch-015.md) · [Independent review](research/reviews/batch-015-independent.md)

## Batch 016

A launch-bound CPU observer rejects the stale-window regression. The
eligible frozen run measured 3.73% lower median paired latency for all
grouped Trace with the asymmetric return, below the 5% target. With
one realized return shared by all arms, mixed Trace passes the sampled
full-ring contract and loads 120 MiB fewer key coefficients than native.
Both mixed timing windows are diagnostic. The 128-schedule oracle
identifies the minimum resident union, and Lean checks the conditional
phase recurrence, selection and CRT centering handoff.
[Results](research/decisions/batch-016.md) · [Verification](research/reviews/batch-016-verification.md)

## Batch 017

Consumer-specific native key caps preserve every matched ciphertext
output across two real refresh-and-projection cycles at N=32768.
Native and mixed each load 800 MiB fewer key coefficients and show
about 800 MiB lower peak RSS. Mixed saves 120 MiB against capped
native, below the independent 10% target. The timing window was
excluded for sampled interference. Lean proves active-prefix
accumulator and lowering equality for the same realized rows.
[Results](research/decisions/batch-017.md) ·
[Independent review](research/reviews/batch-017-independent.md)

## Batch 018

An untimed full-ring audit observed `native-24129` at Q5/P0 in
both StC cycles and checked every retained residue and the
serialized checkpoint bytes. The compact key occupies 21 MiB,
down from 153 MiB. Lean proves the least sufficient cap from
maximum compatible demand, and its selector agrees with the
independent oracle on all 128 schedules. The balanced timing
protocol is ready. Shared CPU contention blocked launch.
[Decisions](research/decisions/batch-018.md) ·
[Independent review](research/reviews/batch-018-independent.md)

## Run locally

Use Elan, Git, Python 3.10 or newer and Go 1.25.2. The pinned Lean version and Mathlib revisions are loaded by Lake. The mathematical library and exact runner use Lean and Mathlib. The encrypted comparison is a separate pinned Go module.

```sh
tools/cache.sh
tools/verify.sh
```

`tools/cache.sh` fetches Mathlib artifacts for the imported modules. Lake otherwise builds the same pinned dependencies from source. Later verification runs reuse existing object files. Verification checks the library with the bundled Lean kernel replay, generates the axiom inventory, compares the current theorem signatures with the [reviewed snapshot](research/theorem-statements.txt), checks exact references, and runs the CPU CKKS fixture. See `.check/axioms.json` for the declaration-level axiom inventory.

A standalone Rust checker is available as an additional check with a Rust and Cargo installation. It builds the pinned exporter and checker inside the ignored `.tools/checkers` directory and exports the accepted declarations and their dependencies. The ordinary Lake build stays independent of those tools.

```sh
tools/check-independent.sh
```

To inspect module dependencies, run `lake env lean --deps Mollu/Diagonal.lean`. After the independent check, the emitted `.check/theorems.ndjson` contains the dependency closure of the registered proofs. Selected theorem dependencies can also be queried with `#print axioms Mollu.Diagonal.apply_compose` in Lean.

## Reproduce the CPU evidence

Run from the project root.

```sh
(cd experiments/ckks && GOMAXPROCS=2 go test -v -count=10 ./...)
(cd experiments/ckks && GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkTransformRefresh$' -benchtime=350ms -count=7 -cpu=1 -benchmem)
python3 -m experiments.finite
```

The saved timing samples, parameter primes, error observations and analysis are in [benchmarks](benchmarks/README.md). The [frozen targets](research/batch-001-spec.md), [assumptions](research/assumptions.json), [baseline map](research/baselines.md), [literature](research/literature.md), [counterexamples](research/rejected/batch-001.md), [independent review](research/reviews/batch-001.md), and [current agenda](research/agenda.md) preserve the research decisions. [Verification record](research/reviews/batch-001-verification.md), [Tooling survey](research/tooling.md)
