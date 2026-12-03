# Batch 001 CPU evidence

## CKKS refresh and projection

Measured 2026-12-01 on an Apple M1 Max with macOS ARM64, Go 1.25.2 and Lattigo v6.2.0. Results are medians of seven separately timed Go bench sample means per row. Each shape uses a matched input and evaluator-key superset for both paths. The benchmark uses one Go scheduler thread with `-cpu=1` and 350 ms per sample. The order is grouped by variant.

| Workload | Path | Full refresh + projection (ms) | Suffix after EvalMod (ms) | Useful full slots/s |
| --- | --- | ---: | ---: | ---: |
| Aligned | Separate | 16.336 | 1.425 | 7,836 |
| Aligned | Fused | 16.079 | 1.281 | 7,961 |
| Expanding | Separate | 16.561 | 1.710 | 7,729 |
| Expanding | Fused | 17.585 | 2.778 | 7,279 |

The aligned full timing ranges overlap (16.256–16.426 ms and 16.011–16.327 ms). The aligned suffix is about 10% faster in median sample means. The expanding suffix is about 62% slower. Full runs include the prefix and input copy. Suffix timing uses one untouched pair of already evaluated EvalMod outputs. Setup, public mask composition and encoding, key generation, input encryption and correctness decryption are outside both timers. [Raw timings](ckks-refresh-m1-max.txt), [Machine-readable reduction and range](ckks-refresh-m1-max.json)

| Workload | Path | Compared suffix rotations | Public mask products | Encoded mask coefficient bytes | Required Galois keys | Required serialized Galois bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Aligned | Separate | 5 | 10 | 192,512 | 14 | 8,870,624 |
| Aligned | Fused | 4 | 8 | 163,840 | 14 | 8,870,624 |
| Expanding | Separate | 10 | 24 | 393,216 | 15 | 9,504,240 |
| Expanding | Fused | 22 | 128 | 2,621,440 | 25 | 15,840,400 |

The compared suffix counters cover the last SlotsToCoeffs factor and the application map. Required Galois keys count the whole program including the shared stages and complex conjugation. Both variants allocate the same complete evaluation-key superset for their shape, 10,146,237 serialized bytes aligned and 17,749,725 bytes expanding. The required-key bytes are a sum over the subset and exclude relinearization and encapsulation keys. Encoded mask coefficient storage uses the allocated $Q,P$ limbs. Go `B/op` counts allocations, and peak live memory is open.

The profile uses $N=256$, 128 full complex slots, input level 0, log scale 39, log message ratio 10, and stock CKKS refresh with a three-factor final decode. The fixture uses a 64-weight ternary secret and symmetric input encryption. The common toy profile is unestimated. Both normalized variants output level 2 at the same default scale and degree. The fused path before level drop restores level 3 and passes the same checks. The stock tail uses one more rescale because it applies the public projection separately. Lattigo's native last DFT factor uses four rotations, optimal for its eight active offsets within the one-layer BSGS model. The encoded standalone projection and fused final factor pick the fewest rotations over all supported power-of-two split widths, then a smaller distinct key set.

Over ten repetitions with fresh keys, four input profiles per shape were checked against a clear linear application. Worst absolute errors for aligned separate/fused were $2.8560\times10^{-6}$ and $2.8558\times10^{-6}$. For expanding separate/fused they were $2.9668\times10^{-7}$ and $2.9661\times10^{-7}$. This was zero observed errors exceeding $10^{-5}$ on 40 inputs per shape and variant. It is finite numerical evidence with no tail estimate. The two shapes have different projections and their errors are interpreted only within each paired comparison. [Correctness logs](ckks-refresh-correctness-m1-max.txt), [Methods](../research/fusion.md)

Recreate the summary JSON from new or saved raw files.

```sh
python3 tools/summarize-bench.py \
  benchmarks/ckks-refresh-m1-max.txt benchmarks/ckks-refresh-correctness-m1-max.txt
```

## Exact experiments

`exact-batch-001.json` records finite cross-checks of the modular slot vectors, least declared public precision costs, rectangular matrix contraction, rebased BSGS scheduling, and rejected shared-mask model. `tools/verify.sh` recreates these outputs in `.check/exact.json`. The exact results support the reference semantics and counterexamples. [Exact transcript](exact-batch-001.json), [Reference source](../experiments/Reference.lean)

## Batches 002–006 evidence

| Evidence | Recorded workload and command |
| --- | --- |
| [Paired N32768 refresh](batch-002-refresh-m1-max.json) and [auxiliary screens](../research/batch-002-refresh.md#auxiliary-modulus-follow-up) | Full interleaved refresh and projection from both layouts, plus numerical comparisons at [one 56-bit prime](batch-004-refresh-aux-56.json) and [two 42-bit primes](batch-004-refresh-aux-42x42.json). The auxiliary screens have zero timed repetitions. [Reproduction and profile](../research/batch-002-refresh.md) |
| [Encrypted attention](batch-002-matrix-ckks.json) and [exact layout model](batch-002-matrix-exact.json) | Two actual ciphertext contractions, rectangular prefill/one query and reusable cache appends. Matrix-native estimates are recorded separately. [Methods](../research/batch-002-matrix.md) |
| [Encrypted plans](batch-002-planner-cpu.json) and [exact frontiers](batch-002-planner-exact.json) | Canonical, rebased, shared composite routes and a level-aware multi-operator key choice at common output. [Reproduction](../research/batch-002-planner.md) |
| [Foundation vectors](batch-002-foundations.json) and [projected product](batch-004-projected-product.json) | Exact ring arithmetic, dead even/odd interface and degree-two switching. Commands are `python3 -m experiments.foundations` and `python3 -m experiments.projected_product`. |
| [Local Go results](batch-002-003-local.txt) and [sibling seeded rotation](batch-002-baseline-seeded-rotation.txt) | Five samples for each indexed mask slice and correction basis, and independent full-rotation expand-once and on-demand results. Different kernels stay separately labeled. [Seed methods](../research/literature/evaluation-key-security.md#streaming-prior-art-and-measurements) · [Correction basis](../research/constructions/correction-basis.md) |
| [Public precision replay](batch-002-precision-replay.json) | Replayed offline CKKS error and median cost into the Lean selector. `tools/verify.sh` rechecks the independent predictions. |
| [RNS partition model](batch-005-rns-partitions.json) | 64 exact ciphertext switches and the 17-prefix group-count oracle, with modeled top-level bytes. [Reproduction](../research/continuation.md) |

| [Grouped switch benchmark](batch-006-grouped-switch-m1-max.txt) | Complete-Q standalone RNS phase evaluation, exact and native boundary comparison, and three CPU timing samples per path. [Reproduction](../research/constructions/rns-partitions.md#batch-006--executable-rns-switch) |

Interpret times and failure events inside the individual workload contracts. CPU latency data come from macOS ARM64. The experimental profiles have no normalized concrete security claim.

## Batches 007–009 evidence

- [Joint planning](batch-007-rns-planner.json) enumerates contiguous and noncontiguous pair groupings at seven actual auxiliary bases, records separate modeled peak-resident and traffic objectives, and rechecks 340 lower-prefix phase cases in exact arithmetic.
- [Paired N32768 standalone switches](batch-007-kernels-m1-max.json) hold the key bank and auxiliary basis fixed within each exact profile, with a separate native reference. [Two-36 calibration](batch-007-aux36-m1-max.json) is an untimed accuracy check.
- [Indexed N32768 switch](batch-008-kernels-m1-max.json) checks the 14-row arbitrary versus 15-row contiguous comparison at the same two-35 basis, with three paired timings and raw error observations.
- [Fundamental branch projection](batch-007-branch-projection.json) preserves finite root, product and rotation checks. [Rotation and relinearization](batch-009-grouped-operations.txt) records related-key operation correctness on the small fixture.

## Batches 010–013

- [Balanced two-35 rerun](batch-010-prefix35-confirmatory-m1-max.json) records 24 paired switches over four key draws and supersedes the archived three-pair timing. [Transform ablation](batch-010-prefix-ablation-m1-max.json) includes observed limb counts. [Paired replay](batch-010-prefix-paired-summary.json) retains variability and seed blocks.
- [Asymmetric refresh](batch-011-asymmetric-refresh.json), [strict-gate rerun](batch-011-asymmetric-refresh-strict-m1-max.json) and [two-cycle replay](batch-011-asymmetric-refresh-replay.json) give the actual per-stage errors and output levels. [Isolated switches](batch-011-asymmetric-isolated-m1-max.json) check the same three asymmetric bases outside refresh.
- [Key transcript](batch-011-key-transcript.json) describes the key exposure implied by the fixture. [Empirical precision replay](batch-011-precision-replay.json) feeds the stage output to the verified selection rule.
- [Scalar auxiliary-drop limit](batch-010-cross-basis.json), [composite branch witness](batch-012-branch-recovery.json), [secret basis scheduling](batch-013-secret-basis.json) and [shared-square CKKS errors](batch-013-shared-error-m1-max.json) record the mathematical and separate discovery screens. [Reproduction and decisions](../research/decisions/batches-010-013.md)

[Reproduction, parameter scope and comparisons](../research/constructions/joint-rns-planning.md)
## Batch 014

- [Controlled Trace confirmation](batch-014-trace-confirmation-m1-max.json) uses three fresh same-input A/B/C/D/E blocks. [Independent replay](batch-014-trace-review-summary.json) covers residual norms, exact digit products, timing order and the scratch accounting. [Boundary probes](batch-014-trace-native-boundaries.json) establish crafted native/exact differences.
- [One-row return against lazy accumulation](batch-014-sparse-return-lazy-baseline.json) records 16 paired return inputs in isolated processes. [Paired statistics](batch-014-sparse-return-lazy-summary.json) separate loaded keys, allocations, RSS and phase error.
- [Stage planner](batch-014-trace-planning.json), [uniform and staged projection sample](batch-014-trace-plans-m1-max.json), [shared-score replays](batch-014-shared-score-m1-max.json) and [exact key transcript](batch-014-trace-transcript.json) record the bounded supporting experiments. [Reproduction commands](../research/decisions/batch-014.md)

## Batch 015

- [Layout pilot](batch-015-layout-pilot-m1-max.json) forks the same pre-Trace ciphertext on each draw. The indexed layout advances by the frozen tie rule. [Pipeline pilot](batch-015-pipeline-pilot-m1-max.json) sets the confirmation budget.
- [First full campaign](batch-015-pipeline-overlap-m1-max.json) and [second full campaign](batch-015-pipeline-build-overlap-m1-max.json) passed the chained ciphertext gates. Both have overlapping CPU activity. Their timings are diagnostic. [Overlap record](batch-015-overlap-evidence.txt) · [Second window](batch-015-build-overlap-window.json) · [Aborted attempt](batch-015-aborted-window.json)
- [Independent replay](batch-015-pipeline-diagnostic-review.json) verifies manifest closure, exact products, order, the two output gates and timing summaries. [Decision and commands](../research/decisions/batch-015.md)

## Batch 016

- [Eligible frozen bundle](batch-016-frozen-confirmation/review.json) records the 3.73% paired reduction and both missed targets. Its expected launch, exact report, observer and process log are preserved together.
- [First same-return bundle](batch-016-mixed-one-p-interference/review.json) and [retry](batch-016-mixed-one-p-retry-interference/review.json) capture bound numerical and memory evidence. CPU interference excludes both from timing targets.
- [Exact full-prefix oracle](batch-016-trace-schedule-oracle.json) lists all 128 schedules at each fixed return basis. [Small seven-step run](batch-016-mixed-seven-step-small-m1-max.json) and [independent receipts](batch-016-independent-receipts.json) check the measured schedule and phase on the smaller fixture. [Decisions and reproduction](../research/decisions/batch-016.md)

## Batches 134–137

- [Exact integer gate width](batch-134-integer-gate-width.json) evaluates 15 dyadic profiles over the shared 32-query roster and disjoint warmup. The smallest accurate profile requires a 548-bit centered modulus.
- [Feature panels](batch-135-feature-panels-raw.json) compare four native layouts on four balanced blocks. [Paired complex](batch-137-complex-panel-control-raw.json) compares the faster single-complex-panel layout to native real CKKS. Timings are diagnostic.
- [Exact BGV slot oracle](batch-136-nibble-table-fold-exact.json) matches independent direct selection and passes the finite accuracy contract. [Initial encrypted pilot](batch-136-nibble-table-fold-pilot.json) and [wider pilot](batch-136-nibble-table-fold-wider-pilot.json) identify two distinct phase boundaries that fail. Neither is a timed performance observation.
- [Paired and phase replay](batches-135-137-packed-gate-replay.json), [decisions and commands](../research/decisions/batches-134-137.md), and [independent review](../research/reviews/batches-134-137-independent.md) give the exact scope of all results.

## Batch 138

[The bin-local grid receipt](batch-138-bin-local-grid.json)
records the signed range and exact witness arithmetic for
both fixed profiles. The local full scan needs the pinned
checkpoint in Prune FHE. The lightweight receipt replay
needs only the archived integer data. [Construction and commands](../research/batches/138-bin-local-field.md)

## Batches 139–144

- [Original F25 pilot](batch-139-bin-local-direct-raw.json), [signed mask](batch-140-bin-local-mask-compact-raw.json), and [wider Q](batch-140-bin-local-mask-headroom-raw.json) separate the exact local head result from the failing public mask.
- [Wide-switch direct](batch-141-bin-local-switch-direct-raw.json) and [composed](batch-141-bin-local-switch-composed-raw.json) establish the one-key stage checks and actual key footprints. [B142 fresh paired draws](batch-142-bin-local-paired-raw.json) retain both accuracy failures.
- [B143 guarded broadcast](batch-143-bin-local-broadcast-raw.json) records four qualified diagnostic pairs plus eight independent BGV phase draws. [Replay](batches-139-143-bin-local-native-replay.json) audits key caps, stage digests, paired data and the exact packet-count wire crossing.
- [B144 finite affine scan](batch-144-bin-local-affine-grid.json) verifies the full nominal grid at the same field with two weights. [Decision and reproduction](../research/decisions/batches-139-143.md) · [Next affine profile](../research/batches/144-bin-local-affine-grid.md) · [Local verification](../research/reviews/batches-139-144-verification.md)

## Batch 145

[Encrypted pilot](batch-145-bin-local-affine-pilot-raw.json),
[balanced campaign](batch-145-bin-local-affine-campaign-raw.json)
and [replay](batch-145-bin-local-affine-replay.json) record
the native affine outcome against cubic BGV and paired-complex
CKKS at the prepared 32-query cut. [Specification, decision and commands](../research/batches/145-encrypted-affine-cut.md) · [Local verification](../research/reviews/batches-145-147-verification.md)

## Batches 146–147

[Raw-selector obstruction](batch-146-raw-selector-obstruction.json)
records the exact root cardinality and ingress counterexamples.
[Round-free F28 grid](batch-147-bin-local-round-free-grid.json)
records all failure counts, three exact witnesses and the
centered width at the fixed profile. [B146](../research/batches/146-raw-selector-depth.md) ·
[B147](../research/batches/147-round-free-affine-ingress.md)

## Batches 148–151

[Repeated wrap masks](batch-148-blocked-affine-raw.json),
[the initial parity error](batch-149-sheared-affine-row-parity-diagnostic-raw.json)
and [corrected dense transport](batch-149-sheared-affine-corrected-raw.json)
preserve the two layout failures and isolate the issuer bug.
[Character pilot](batch-150-character-affine-pilot-raw.json),
[balanced timing](batch-150-character-affine-campaign-raw.json)
and [strict replay](batches-148-150-character-layout-replay.json)
record the phase-margin gain and latency trade-off.
[F29 exact grid](batch-151-round-free-character-grid.json)
records the fixed-profile failure and signed range.
[Commands](../research/batches/150-character-affine.md#reproduction)

## Batches 152–153

[F30 full grid](batch-152-round-free-f30-grid.json),
[encrypted diagnostic](batch-153-round-free-character-pilot-raw.json),
[balanced comparison](batch-153-round-free-character-campaign-raw.json)
and [strict replay](batch-153-round-free-character-replay.json)
bound the wider field, all-slot accuracy and native wire
result. [Commands and scope](../research/batches/153-encrypted-round-free-character.md) · [Local verification](../research/reviews/batches-148-153-verification.md)
