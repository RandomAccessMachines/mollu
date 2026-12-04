<p align="center">
  <img src="assets/mollu-banner.png" alt="MOLLU (몰?루) — Machine-checked Oblivious Lattice Lab for Unknowns" width="100%" />
</p>

<h1 align="center">MOLLU (몰?루)</h1>

<p align="center">
  <strong>M</strong>achine-checked <strong>O</strong>blivious <strong>L</strong>attice <strong>L</strong>ab for <strong>U</strong>nknowns
</p>

<p align="center">
  <img alt="Lean 4.29.1" src="https://img.shields.io/badge/Lean-4.29.1-3b82f6?style=flat-square&logo=lean&logoColor=white" />
  <img alt="Go 1.25.2" src="https://img.shields.io/badge/CKKS_CPU-Go_1.25.2-00ADD8?style=flat-square&logo=go&logoColor=white" />
  <img alt="Python 3.12" src="https://img.shields.io/badge/Finite_Models-Python_3.12-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img alt="Verification" src="https://img.shields.io/badge/Proofs-Kernel_Checked-10b981?style=flat-square" />
</p>

<p align="center">
  <em>"What's inside the ciphertext?" — <strong>몰?루</strong> (dunno?)</em><br />
  <em>"Does this clever new FHE trick actually work?" — <strong>몰?루</strong>, let's prove or break it.</em>
</p>

---

## Why *Mollu* (`몰?루`)?

In Korean internet culture, **`몰?루`** (*mollu*) is the art of cheerfully shrugging *"I have no idea?"*. Turns out that's the single most honest motto for **Fully Homomorphic Encryption (FHE)** research:

- **M** — **Machine-checked**: registered Lean 4 theorems are replayed by the kernel, tracked in an axiom inventory, and independently checked with nanoda when available. Finite calculations and numerical experiments have separate reproducible checks.
- **O** — **Oblivious**: homomorphic computation operates on encrypted data without ever peeking at the plaintext.
- **L** — **Lattice**: RLWE/RNS polynomial rings, CKKS bootstrapping & refresh, rotations, switching keys, and matrix contractions.
- **L** — **Lab**: small, fast, falsifiable research batches—where counterexamples and dead ends are documented just as proudly as wins.
- **U** — **Unknowns**: both the encrypted values you *cannot* know and the open cryptographic questions we test against reality.

## What Mollu Is For

FHE literature is packed with clever ideas that look great on a whiteboard until noise blows up, a key bank balloons by 800 MiB, or a subtle mask reuse leaks the secret. **Mollu** is a CPU-first cryptography research lab built to separate real FHE breakthroughs from wishful thinking:

1. **Specify & Prove (`Mollu/`)** — Freeze theorem targets before writing proofs; check algebraic identities, error envelopes, Pareto planners, and finite security games in Lean 4 + Mathlib.
2. **Attack & Falsify (`research/`)** — Independently stress-test assumptions, hunt for distinguishing attacks and algebraic obstructions, and archive rejected ideas with reproducible counterexamples.
3. **Measure on Real Ciphertexts (`experiments/`)** — Pair exact finite Python models with encrypted Go CKKS and BGV benchmarks on CPU, keeping correctness, security games, complexity models, numerical precision, and wall-clock latency strictly separate.

### Lab Snapshot

| Track | Headline verified or measured outcome |
| --- | --- |
| **Compact key prefixes** | Consumer-specific native key caps cut key loading & peak RSS by ~800 MiB across two real `N = 32768` refresh-and-projection cycles; compact key shrinks from 153 MiB to 21 MiB, with a Lean-verified least-sufficient cap selector matching all 128 oracle schedules. |
| **Joint RNS & Trace planning** | Verified Pareto frontier pruning & grouped switching cuts `N = 32768` paired switch latency (`173.7 → 147.2 ms` with two 42-bit primes; `158.97 → 146.16 ms` indexed with two 35-bit primes) and reduces isolated Trace/return latency while passing 128-slot two-cycle encrypted replays. |
| **Refresh & rotation schedules** | Exact Lean bounds for aligned refresh-boundary fusion and rebased BSGS rotation origins (e.g., 4 rotations & 2 new keys → 3 rotations & 0 new keys on the 16-slot model; partial aligned fusion cuts `N = 32768` suffix median `162 → 149 ms` with an extra level kept). |
| **Falsifications & attacks** | Reused evaluation-key masks expose a bounded gadget payload with a Lean-verified `17/18` distinguisher; exact closure, seam, and negacyclic rotation obstructions formally rule out broken multiplication and single-branch shortcuts. |

---

## Research Log

Every batch links its frozen claims, proofs, measurements, and independent reviews.

### Current CPU results

At N8192, smaller-message BGV uses **41.49% less paired median
wall time** and **30.10% fewer serialized bytes** than the qualified
sparse CI-CKKS control on the complete classifier with a live encrypted
square. It also uses **9.13% less paired wall time** than repeated-row
BGV with the same basis and frame sizes. All three arms passed 12
eligible blocks. The measured gain in the BGV comparison comes
mainly from client encoding. Concrete matched security and
full Transformer performance remain open.
[N8192 classifier comparison](research/batches/322-classifier-n8192-live-square.md)

On the fixed 4,096-query trained classifier with a live encrypted
score-contrast square at N4096, retained BGV uses **44.97% less paired
median wall time** and **34.47% fewer tight-frame bytes** than
qualified H47 CI-CKKS. Both plans pass every accuracy gate across
12 eligible pairs with fresh keys. The profiles have different ring
structures and modulus products. Matched security and further
encrypted continuation remain open.
[Complete classifier-square comparison](research/batches/313-keyless-continued-client.md)

On the prepared 32-query two-token attention projection,
affine bin-local BGV takes **61.288 ms** median online CPU
against **183.175 ms** for paired-complex CKKS across six
diagnostic paired blocks. The affine arm passes every
sampled accuracy check under 15 fresh keys, including its
pilot and phase cohort. The native key bank and first
packet save 5.24 MB, with 604 B more wire for each later
packet. A modeled prime-bit codec favors CKKS on this
workload. Encrypted preparation, later layers and security
equivalence remain open.
[Native affine comparison](research/batches/145-encrypted-affine-cut.md) ·
[Affine grid](research/batches/144-bin-local-affine-grid.md)

An exact character pairing now replaces the dense masks
in head aggregation. On four paired key blocks, the
largest observed terminal coefficient residual fell from
4,350,658,434 to **1,812**. In six fresh blocks the
character path takes **66.194 ms** median online CPU
against **61.834 ms** for the paired affine BGV control
and **184.627 ms** for paired-complex CKKS. It leaves the
native packet size unchanged. Lean checks the quarter-turn
orbit and exact pairing. The headroom supports investigating
a cheaper single-value-product continuation. The fixed F29
profile failed one of 16,777,216 finite features before
encrypted execution.
[Character contraction](research/batches/150-character-affine.md) ·
[F29 counterexample](research/batches/151-round-free-character-grid.md)

The F30 follow-up computes the two affine terms before a
single encrypted value product, removing one prepared
ciphertext. It passes all 16,777,216 finite features and
20 encrypted packets. On the same 32-query cut it takes
**66.379 ms** median online CPU versus **184.337 ms** for
paired CKKS and sends **16.65% fewer native bytes** per
packet. Paired F25 BGV still uses less CPU. A modeled
prime-bit codec favors CKKS. Equivalent security and the
complete encrypted input path remain open.
[F30 finite grid](research/batches/152-round-free-f30-grid.md) ·
[F30 native result](research/batches/153-encrypted-round-free-character.md)

The 32-query CKKS control now starts from separate encrypted query,
key and projected value inputs. It passes all sampled features at
**241.8895 ms** median diagnostic CPU. The exact two-limb BGV producer
computes the query/key gap in **7.136 ms**. It wins that isolated block
against narrower F14 and centered-split alternatives.
[Encrypted projection control](research/batches/154-encrypted-projection-control.md) ·
[Paired native gap](research/batches/157-two-limb-gap.md)

The isolated scalar P8 first block uses **9.07% fewer serialized
key bytes** and **242.9 MB lower median peak RSS** than delayed P15.
Its eligible paired median CPU is **7.54% lower**, with a loss in one
of four draws that misses the frozen speed target. A separate rewrite
reduces the scalar inverse from seven to four relinearized products
and preserves the sampled trained output bit for bit. The rewrite's
runtime remains unmeasured. [Isolated first block](research/batches/210-isolated-first-block.md) ·
[Shared square](research/batches/215-common-rms-square.md)

The prepared BGV receiver folds all eight heads by one coefficient
product. A same-input comparison reduced wrong residues from **654
of 768 to zero** by lowering after the product. An exact packed
experiment retains four queries per ciphertext under the value-only
unit error box. Eight
already produce a wrong residue at the same Q0. Four smaller fields
fit the entire 32-query packet in an exact joint unit-error model.
All three-field choices in that full-packet catalog fail. Encrypted
gain assembly, protected continuation and matched security remain open.
[Native receiver](research/batches/214-delayed-coefficient-fold.md) ·
[Packed error frontier](research/batches/216-query-crt-head-fold.md) ·
[Full packet with smaller fields](research/batches/217-small-field-occupancy.md)

Three coefficient dot batches can now share one protected ring
pair. The fused schedule halves the automorphism count and uses
**42.97% less paired median diagnostic CPU** for packing, or
**20.38% less** including the common dot, against the two-step
trace comparator. Both arms pass their sampled phase gates.
The scalar lookup failed its output gate and was too expensive.
Packed nonlinear gain, complete attention cost, and matched
security remain open.
[Aligned gain decision](research/decisions/batches-158-163.md) ·
[Reproduction](research/batches/158-163-reproduction.md)

The fused BGV dot now reaches 256 correct protected real phases.
Moving coefficient selection into the sparse return reduces the
short-profile transport from **178.43 ms to 144.82 ms** in
independent diagnostic runs. The shorter transport still uses
**150.22 MB** of serialized keys before gain and value evaluation.
The deep key model and missing encrypted tail gate further work.
[Projected return](research/batches/166-projected-return.md) ·
[Independent review](research/reviews/batches-165-166-independent.md)

The reduced-ring transport passes all **1,024** sampled gap
checks and returns both protected signs in four independent
draws. Its paid key bank is **49.01 MB**. An exact collision
rules out extending the fixed sign chart to the pinned input
domain. The direct serial PBS plan also misses the full
attention budget. [Protected sign experiment](research/batches/178-module-sign-return.md)

A split-field gain chart meets the full prepared attention
output tolerance when given an accurate final rounded address.
The priced protected initializer exceeds the complete CKKS
key budget. Exact characters at the original input prime
avoid the second address rounding, while both tested nominal
fits fail at adjacent phases. The fixed smaller CKKS key
profile also fails its held-out complex-gap gate.
Exact address arithmetic preserves the guarded chart on all
264 input lanes at the transported modulus.
[Guarded field chart](research/batches/184-periodic-state.md) ·
[Prime-aligned control](research/batches/186-prime-character.md) ·
[Address arithmetic](research/batches/187-address-correction.md) ·
[Held-out encrypted result](research/batches/183-b179-holdout.md)

The shared-power CKKS projection reduces paired diagnostic
CPU by **14.20%** and serialized keys by **21.15%** on the
32-pair workload. Both arms begin at separate encrypted
Q/K/value projections. A separately provisioned CKKS control
carries those inputs and an encrypted skip through the model's
first residual and RMSNorm, with maximum sampled original-model
component error **6.94e-4**. With that common six-level budget,
the paired projection-to-RMSNorm workload reduces diagnostic
CPU by **8.81%** and serialized keys by **9.68%**. Allocation
volume increases **20.04%**. [Shared projection](research/batches/168-shared-weighted.md) ·
[Paired encrypted successor](research/batches/171-shared-rms-pair.md)

The 18-prime CKKS schedule with real projection passed sixteen
encrypted requests for the complete position-zero Stories260K first
layer. Against the qualified 20-prime schedule, it used **11.11% less
paired median CPU time**, **10.39% fewer serialized key bytes**, and
**9.52% fewer ciphertext round-trip bytes**. All twelve timed pairs
favored the shorter circuit across four key draws. The CPU window
lacked a cooperative reservation, so the timings are diagnostic.
Uniform precision and security equivalence remain open.
[Batch 092](research/batches/092-real-projected-commuted.md) · [Independent review](research/reviews/batch-092-independent.md)

On two-token attention, shared difference extraction failed
precision on actual ciphertexts. Four direct small-ring rotations
with cubic coefficients passed the sampled feature checks and
used **75% fewer raw key bytes** and about **10% less diagnostic
CPU** than the single interleaved rotation at the same gadget
depth. Follow-up adaptive rounding lowered address RMS by
**14.8%** versus fixed mean compensation on four held-out key
draws. A raised three-digit lookup meets every sampled numeric
gate in its original campaign. Its actual carries defeat the
priced scalar CKKS return at the available depth. A three-field
BGV continuation now returns complete projected features from
prepared encrypted lookup and unary inputs. The realized
torus transport supplies a single exact field, which has too
little range and error headroom for the declared continuation.
The tuned CKKS control completes the encrypted gate, value
product and head fold. Matched security and a cheaper
end-to-end alternative remain open.
[Batches 101–106](research/decisions/batches-101-106.md) · [Batches 107–110](research/decisions/batches-107-110.md) · [Continuation](research/continuation.md)

The wide-integer path now evaluates the complete two-token
cubic on masked lookup ciphertexts given prepared encrypted
gap powers. All eight measured outputs were exact, while
repeated Horner failed the final check on all eight. Paired
coefficient tiles roughly halved CPU time versus separate
lookup at the first Horner step on its matched diagnostic.
The guarded full cubic then reduced rotations from 11 to 8
and paired diagnostic CPU time by 27.1%, with exact even
coefficients in all 12 paired packets. Server-side gap
preparation, encrypted value folding and joint security
remain open.
[Wide integer decisions](research/decisions/batches-111-117.md)

Server conversion of the first gap power now has matched
fresh controls and an instrumented Trace. Fine switch keys
cut the measured Trace residual by 15.3×. Every converted
operand still missed the full even-output contract. Lean
proves the required factor for uniform linear same-ring
constant extraction. A stride-based value layout avoids
that extraction, yet inherited weight error still exceeded
the application gate in direct arithmetic.
[Gap and value decisions](research/decisions/batches-118-122.md)

A shared coefficient lookup now feeds two small fields into
prepared encrypted multiplication. On all 24 sampled packets
it preserves every coefficient and takes about half the
diagnostic CPU time of separate lookups. The eight-head,
four-feature value fold exposes the next constraint. Each
weighted head is exact, while the bundled path misses two
of 48 final residues after addition. Lean establishes the
minimum phase-error multiplier for an exact single-carrier
two-field scalar read. Full CRT range, operand preparation,
and a matched advantage over the packed CKKS cut remain open.
[Coefficient-field decisions](research/decisions/batches-123-127.md)

The five-digit bundle preserves all 64 sampled final residues
in the four-feature fold, with 21.7% lower paired diagnostic
CPU and 66.5% more serialized reusable keys than separate
lookup. Rounding prepared weights reduces the required signed
output width from 59 to 32 bits over the complete finite
Stories260K two-token grid. A larger rounding shift fails
on held-out pairs. The four-field encrypted reconstruction
and a fair full CKKS comparison are still open.
[Deep-bundle and rounding decisions](research/decisions/batches-128-129.md)

A two-lane phase projection now preserves all 64 encrypted
projected-value features on the sampled four-field workload.
It reduces prepared input from 545.5 MB to 34.1 MB per
query. The projected bundle takes 1.485 s online CPU. A
stronger terminal CKKS control takes 0.390 s for one query
and 0.388 s for 32 distinct queries, using 5.8 MB of
prepared input per packet. Blind rotation remains the
hybrid's bottleneck.
[Full-feature results](research/decisions/batches-130-133.md)

On that same 32-query terminal cut, paired-complex CKKS
now takes **182.641 ms** median diagnostic CPU. It is
**9.41% faster** by paired median than native real CKKS,
with identical ciphertext and reusable-key serialization.
Both profiles pass the sampled accuracy gate. The exact
integer polynomial needs 548 centered bits at its narrowest
passing scale. A factored BGV lookup reads its coefficients
correctly. Two encrypted profiles then fail at the weighted
product or final head gather. Bin-local cubic coordinates
reduce the required plaintext prime by about 32× on the
complete finite model. The smaller field still needs a
native encrypted test.
[Batches 134–137](research/decisions/batches-134-137.md) · [Batch 138](research/batches/138-bin-local-field.md)

### Batches 014–023

| Batch | Summary | Evidence |
| --- | --- | --- |
| **Batch 023** | Bound the scalar EvalMod analysis to the realized Lattigo ratio and coefficients. The strict refresh catalog remains empty. Corrected exposure and calibration inputs and ran pinned ordinary-LWE checks. In the encrypted residual RMSNorm fixture, folding common scaling into the initializer used 17 levels, versus 18 with physical scaling and 21 with tuned explicit normalization. | [Corrections and experiment](research/decisions/batch-023.md) |
| **Batches 019–022** | Lean proves CI subring and packing identities, projective RMSNorm cancellation and perturbation bounds, conditional real error propagation, and key-graph order obstructions. CI timing uses stock converted refresh and is exploratory. The Chebyshev comparison is a finite grid with modeled depth. | [Corrected decisions](research/decisions/batches-019-022.md) |
| **Batch 018** | Untimed full-ring audit observed `native-24129` at `Q5/P0` in both StC cycles and verified every retained residue and serialized checkpoint byte. Compact key occupies **21 MiB** (down from 153 MiB). Lean proves the least sufficient cap from maximum compatible demand, agreeing with the independent oracle on all 128 schedules. Balanced timing protocol is ready (launch blocked by shared CPU contention). | [Decisions](research/decisions/batch-018.md) · [Independent review](research/reviews/batch-018-independent.md) |
| **Batch 017** | Consumer-specific native key caps preserve every matched ciphertext output across two real refresh-and-projection cycles at `N = 32768`. Native and mixed each load **800 MiB fewer** key coefficients and show ~800 MiB lower peak RSS. Mixed saves 120 MiB against capped native (below the 10% target); timing window excluded for sampled interference. Lean proves active-prefix accumulator and lowering equality for the same realized rows. | [Results](research/decisions/batch-017.md) · [Independent review](research/reviews/batch-017-independent.md) |
| **Batch 016** | Launch-bound CPU observer rejects the stale-window regression. The eligible frozen run measured 3.73% lower median paired latency for all-grouped Trace with asymmetric return (below the 5% target). With one realized return shared by all arms, mixed Trace passes the sampled full-ring contract and loads 120 MiB fewer key coefficients than native (timing windows diagnostic). The 128-schedule oracle identifies the minimum resident union; Lean checks conditional phase recurrence, selection, and CRT centering handoff. | [Results](research/decisions/batch-016.md) · [Verification](research/reviews/batch-016-verification.md) |
| **Batch 015** | Both minimal refresh workers carry actual encrypted output into a second refresh and projection, loading one aggregate return row each. The suffix still needs one native Trace key (+13.5 MiB on the grouped full-prefix bank). Two complete encrypted campaigns pass the output contract (timing diagnostic due to CPU overlap). Lean checks exact integer lowering under stated accumulator and remainder assumptions. | [Results and commands](research/decisions/batch-015.md) · [Independent review](research/reviews/batch-015-independent.md) |
| **Batch 014** | Controlled Trace on the same pre-Trace ciphertext reproduces identical native and exact 9-row failures, while smaller-digit exact paths pass every full-ring draw. Fixed 14-row Trace cut median paired latency by **14.45%** vs exact singleton at the same basis; one resident return row cut isolated online latency by **28.08%** vs optimized lazy accumulation while preserving every matched output. Stage-dependent modeling shows conditional tradeoffs, while the best uniform sample already meets the complex projection contract at lower work. | [Results and commands](research/decisions/batch-014.md) · [Independent review](research/reviews/batch-014-independent.md) |

### Earlier Batches (001–013)

<details>
<summary><strong>Batches 010–013</strong> — Balanced two-35 replay, two-cycle refresh contract &amp; branch recovery lower bounds</summary>

The balanced two-35 switch replay gave a median indexed-to-contiguous latency ratio of **0.949** over 24 pairs sharing the complete key bank. At degree `32768`, a grouped sparse-to-dense return followed by native one-prime Trace and the remaining refresh passed the 128-slot output contract, including a two-cycle replay (stock two-prime refresh first lost precision at Trace). Lean proves a restricted full-phase branch recovery lower bound and a deterministic shared-error contrast bound. The richer secret-basis oracle ties or loses against rewritten lazy baselines on two small graphs. A normalized deployment comparison, uniform refresh certification, and joint evaluation-key security remain open.

[Results and reproduction](research/decisions/batches-010-013.md) · [Verification record](research/reviews/batches-010-013-verification.md) · [Next research](research/continuation.md)

</details>

<details>
<summary><strong>Batches 007–009</strong> — Joint RNS Pareto planning &amp; quadratic-tower branch projection</summary>

Joint RNS planning compares fixed-chain grouping and real auxiliary bases using exact error weights, transform counts, and live-key payload. Lean verifies Pareto pruning and frontier composition. The model and Go implementation cover all 17 `Q` prefixes, with a separate exact comparator for nonadjacent pairs. At `N = 32768`, paired same-basis switch medians fell from **173.729 to 147.175 ms** with two 42-bit primes, and from **158.969 to 146.156 ms** using indexed pairs with two 35-bit primes (standalone kernel results; KLSS and Seo–Min are direct precursors).

The fundamental track verified that evaluating one branch of a quadratic tower preserves products when a root exists, established an all-root energy lower bound for the standard even-degree negacyclic branch, and found a rotation obstruction. Rotation and relinearization over the indexed RNS kernel passed separate small tests. Full refresh, the joint key-dependent-message game, and backend refinement remain open.

[Planning and CPU evidence](research/constructions/joint-rns-planning.md) · [Prior art and security](research/literature/rns-joint-planning.md) · [Branch projection](research/constructions/branch-projection.md) · [Current research state](research/continuation.md)

</details>

<details>
<summary><strong>Batches 002–006</strong> — Refresh/precision, CKKS attention contractions, obstructions &amp; RNS partitions</summary>

| Workstream | Verified or measured outcome |
| --- | --- |
| Refresh and precision | Lean checks periodic quotient fusion and complex error propagation. On the `N = 32768` paired run, partial aligned fusion cut suffix median from 162 to 149 ms and retained an extra level. Full-refresh timing ranges overlapped; expanding fusion and a shallower EvalMod mode regressed. One auxiliary prime passed the numerical screen with a larger key bank. [Refresh and precision](research/batch-002-refresh.md) |
| Attention and rotations | Actual CKKS rectangular contractions, persistent cache updates, and rebased/arbitrary rotation schedules. Exact graph optimization separates key bytes, levels, and switch counts. Equivalent native GL execution remains open. [Attention](research/batch-002-matrix.md) · [Planning](research/batch-002-planner.md) |
| New representations and multiplication | Exact closure and seam obstructions reject two fixed public multiplication models. The projected degree-two switch avoids a source self-switch when the graph permits it and equals the optimized kept-output fused construction. [Obstructions](research/constructions/feature-closure.md) · [Projected product](research/constructions/projected-product.md) |
| Switching and key memory | Indexed mask replay found a modulus-framing fault, then tested the corrected interface. Prefix-optimal unequal groups use 14 instead of 17 rows. The standalone encrypted RNS prototype passes phase tests with the full `Q` chain, while native one-56 is faster in the CPU fixture. [Indexed keys](research/constructions/indexed-eval-keys.md) · [RNS groups](research/constructions/rns-partitions.md) |

The [candidate registry](research/candidates.json), [compatibility matrix](research/literature/compatibility.md), [independent review](research/reviews/batch-002-006.md), and [continuation](research/continuation.md) describe the exact security, reproducibility, and refinement scope. Full-FHE security and novelty remain unresolved.

</details>

<details>
<summary><strong>Batch 001</strong> — Refresh fusion, matrix-native arithmetic, precision selection, mask distinguisher &amp; rebased BSGS</summary>

| Candidate | Result |
| --- | --- |
| Refresh-boundary fusion | Exact cyclic support and rotation bounds in Lean. With 128 complex slots, aligned fusion removed one rescale and reduced suffix rotations from 5 to 4. A support-expanding workload raised rotations from 10 to 22. [Manuscript](research/fusion.md) |
| Matrix-native arithmetic | Ordinary coefficient convolution evaluates multiplicatively for all operands exactly when the matrix secret is central. A separate Lean lemma connects Gentry–Lee's constant-coefficient contraction to ordinary matrix multiplication. [Manuscript](research/matrix.md) |
| Precision selection | Verified error-envelope composition, guarded feasibility, and least-cost selection for a finite public catalog. [Manuscript](research/precision.md) |
| Evaluation-key masks | Reused masks expose a bounded gadget payload. Lean verifies `17/18` distinguishing success in the specified finite game. [Manuscript](research/shared-mask.md) |
| Public BSGS origins | Rebasing the two rotation groups can reuse a preexisting key set. On the exact 16-slot example, four rotations and two new keys became three rotations and zero new keys. [Manuscript](research/rebased-bsgs.md) |

The CKKS experiment uses an unestimated reduced-size profile with matched parameters for both paths and covers the local workload. Batch 001 leaves concrete security and executable refinement open. [Candidate registry](research/candidates.json)

</details>

---

## Run Locally

Requires **Elan**, **Git**, **Python 3.12** and **Go 1.25.2**. CI uses Python 3.12.10 and the pinned requirements below. Lake loads the pinned Lean 4 and Mathlib revisions automatically. The encrypted CPU experiments use a separate pinned Go module.

```sh
python3 -m venv .check/python
source .check/python/bin/activate
python -m pip install -r requirements.txt
tools/cache.sh
tools/verify.sh
```

- `tools/cache.sh` fetches Mathlib oleans for the imported modules (otherwise Lake builds the pinned dependencies from source).
- `tools/verify.sh` replays the library through the Lean kernel, emits the declaration-level axiom inventory (`.check/axioms.json`), checks theorem signatures against the [reviewed snapshot](research/theorem-statements.txt), verifies exact finite references, and runs the CPU CKKS fixture.

### Optional Independent Checker (Rust)

With Rust and Cargo installed, you can export accepted declarations and run an independent standalone checker inside the ignored `.tools/checkers` directory:

```sh
tools/check-independent.sh
```

To inspect module dependencies or axioms directly:

```sh
lake env lean --deps Mollu/Diagonal.lean
```

After the independent check, `.check/theorems.ndjson` contains the full dependency closure of registered proofs (or run `#print axioms Mollu.Diagonal.apply_compose` inside Lean).

## Reproduce the CPU Evidence

Run from the repository root:

```sh
(cd experiments/ckks && GOMAXPROCS=2 go test -v -count=10 ./...)
(cd experiments/ckks && GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkTransformRefresh$' -benchtime=350ms -count=7 -cpu=1 -benchmem)
python3 -m experiments.finite
```

## Explore Further

- **Benchmarks & raw samples**: [benchmarks/README.md](benchmarks/README.md)
- **Research state & next questions**: [Current agenda](research/agenda.md) · [Continuation](research/continuation.md) · [Candidate registry](research/candidates.json)
- **Collaborative research**: [Role instructions, scheduling, and promotion](research/operations.md) · [Current handoffs](research/handoffs/compact-attention-and-ckks.md) · [Prune application boundary](research/handoffs/attention-successor.md)
- **Assumptions, baselines & literature**: [Assumptions](research/assumptions.json) · [Baseline map](research/baselines.md) · [Literature](research/literature.md) · [Tooling survey](research/tooling.md)
- **Batch 001 archive**: [Frozen targets](research/batch-001-spec.md) · [Counterexamples](research/rejected/batch-001.md) · [Independent review](research/reviews/batch-001.md) · [Verification record](research/reviews/batch-001-verification.md)
