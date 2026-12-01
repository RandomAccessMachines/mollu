# Batch 014 decisions · Trace, one-row return and application precision

The starting Mollu local and remote main were
`00bad592d33ea5e316fc638535373898207894d3`. Both hosted matrix jobs for
that revision passed. Prune FHE had advanced to clean local and remote
`eb1d106bc1adc0a88ed97e4bb99cccdb2a4f7f8b` after the reviewed
`18ebc92` checkpoint. The Prune study used an isolated worktree and the
current pretrained infrastructure. The coordinate result is commit
`0459df852a094d827ea2e63e2bbabb1211dd5552`. The CPU host was a MacBookPro18,2
with Apple M1 Max and 64 GiB, macOS 27.2.1 (26B131). All opt-in encrypted
results here used the pinned Lattigo v6.2.0 and Go 1.25.2. Full runs had
two Go workers with exclusive windows through the cross-repo timing
coordination file. Theory, source review and deterministic artifact
analysis continued independently.
[Hosted starting-state matrix](https://github.com/RandomAccessMachines/mollu/actions/runs/46729255812) · [Prune starting-state workflow](https://github.com/RandomAccessMachines/prune-fhe/actions/runs/46731827700)

## Scope corrections

The balanced two-35 reanalysis reproduces median paired indexed/contiguous
ratio 0.948662, descriptive IQR 0.935141–0.964390, and 24 wins across four
key draws. There were six observations per draw. Indexed first gives
0.963086 across 12 and indexed second gives 0.943522 across 12.
Per-key medians are 0.954625, 0.941420, 0.952385 and 0.945999.
The indexed implementation uses 14 rather than 15 active rows and 304
rather than 323 limbs. The separate 14-row schedule ablation compares
355 with 304 limbs. Sampler-bounded noise estimates can favor contiguous
grouping even when the indexed switch meets the sampled gate. Both used
the full shared key bank. These remain scoped timing and payload results.
[Exact order and key replay](../../benchmarks/batch-014-evidence-replay.json)

## Surviving improvements

- **Fixed exact grouped Trace.** Same-input A/B/C/D/E controlled phase
  comparisons at degree 32768 show B and C identical across all three
  draws, including native digits and both lowerings. D and E pass the
  same complex output contract. Switching to E from exact singleton
  saves a median 14.45% on the seven-step Trace across 12 paired
  timings. The 14-row variant also completes a two-cycle refresh and
  projection at level 2 and scale 2³¹ with the actual low bridge,
  grouped return and one-P remaining stages.
  [Trace evidence](../constructions/controlled-trace.md)
- **Fixed-prefix one-row return.** For the specialized return, retain the
  sum of the actual active rows and load only that sum in the worker.
  All 16 matched outputs agree with the optimized lazy original bank
  across four fresh key draws. Median paired latency ratio 0.719195
  (descriptive IQR 0.715901–0.728952). Orthogonal process isolation
  measures the 133 MiB to 9.5 MiB return-row change. Median process
  peak through online also decreases from about 194.1 to 70.6 MiB.
  These are the return worker and fixed prefix. Full resident bootstrap
  memory is a separate experiment. The compact one-P comparator is
  still faster on isolated return, with different basis and higher
  coefficient error at this boundary.
  [Isolated deployments](../constructions/sparse-return-deployment.md)

## Negative and conditional results

| Workstream | Disposition and evidence |
| --- | --- |
| Asymmetric native Trace failure | The oversized-digit explanation survives the controlled tests. The sampled B/C agreement weighs against a representative or lowering explanation for these failures. Independent crafted boundary tests still show real implementation differences. [Phase checks](../reviews/batch-014-independent.md) |
| Fresh one-row return | Key issuance gets cheaper and sampled error in the row gets smaller. Output precision improvement remains inconclusive because lowering dominates these samples. The alternate issuance changes the key distribution. [Return results](../constructions/sparse-return-deployment.md) |
| Stage-dependent Trace | Exact public coefficient model finds a 3.82% improvement at equal work over best same-small-P uniform 15. On a frozen full-ring follow-up, the strong uniform 14 passes the actual complex gate at lower modeled work than both uniform 15 and the staged plan. Larger bases also change the feasible uniform model frontier. Do not advance the staged policy for this output contract. [Exact model](../constructions/trace-planning.md) · [Full-ring follow-up](../../benchmarks/batch-014-trace-plans-m1-max.json) |
| Shared-error decision | Model separate rescale and two switching errors for both required score outputs. Trusted post-decode classification certifies both held-out directions where independent marginal error propagation abstains, and rejects the near ties. Direct algebra retains the same expensive square and switch and gets the same decision. Advance only on a graph where the strong direct contrast, CSE, and shared analysis lead to different feasible execution. [Score construction and replay](../constructions/shared-score.md) |
| Prune coordinate transformation | Real Stories260K uses 128 calibration and 169 held-out clear positions, four same-keys-and-input ciphertext accuracy pairs and three distinct held-out token pairs. A lower score proxy yields mixed small precision changes with the same actual key inventory, packing and levels. Identity remains the default. Persistent transformed autoregressive cache remains untested. [Prune report](../../../prune-fhe/research/checkpoint-attention-coordinates.md) |
| Generalized secret bases | Preserve both negative oracle results. For a repeated quadratic ciphertext with two required affine target bases, an optimized shared canonical reduction followed by two switches uses three feature conversions. Independently converting the linear and quadratic features at each target uses four under the same per-feature model. This simple fan-out supplies no reason to resume a cryptographic prototype. Resume only with an oracle win against algebraic rewrite, CSE, and lazy placement. [Existing counterexamples](../constructions/secret-basis-and-shared-error.md) |

The aggregate result exploits the identical digit used by this pinned
sparse encapsulation return. Generic Trace cannot collapse its distinct
digits into one row. The algebra is established distributivity.
Poulpy already exposes a width-restricted single-row sparse-to-dense
construction in a different representation. The contribution here is
a tested adapter and measured prepared RNS return under a fixed real
prefix. KLSS remains a reproduction at its own parameters. Conjugate or
fused-modulus alternatives remain appropriate stronger baselines when
their output and error domains can be matched.
[Prior art](../literature.md) · [Poulpy](https://www.poulpy.dev/docs/bootstrapping/#sparse-secret-encapsulation)

## What the proofs establish

Lean checks strict centering uniqueness, the phase identity with P
invertible in the retained ring, and the exact additive residual
recurrence. A separate bound checks the doubling envelope under declared
coefficient-norm assumptions and monotonicity of its inputs. The score
theorems give a nonlinear square error envelope and a sufficient strict
post-decode decision given bounds on common source errors. Native/exact
phase and representative tests connect these assumptions to the measured
inputs. This evidence does not prove Go refinement or uniform complex
precision. The certified refresh catalog remains empty.
[Trace proofs](../../Mollu/TraceExact.lean) · [Planning bounds](../../Mollu/TracePlanningBound.lean) · [Score proofs](../../Mollu/SharedScore.lean)

## Joint transcript and next experiment

The exact Q/P products and per-rotation row groups are recorded in a
machine-readable inventory. The actual controlled process holds unused
native return material to satisfy the one-P evaluator constructor.
Its full one-P Galois list and relin key are accounted for, as are B/C's
same nine rows and D/E's shared union. Deterministic aggregate and fresh
single-row options have different error laws and exposure, and rotations,
relinearization and the opposing bridge keys are related messages. The
pinned sibling calculator with an iid ternary requirement rejects the
fixed weights. The local Sage executable is absent. Existing ordinary
screens cover much less than this mixed transcript, so there is no new
concrete estimate or security-normalized deployment ranking.
[Exact key inventory](../../benchmarks/batch-014-trace-transcript.json) · [Joint exposure background](../literature/bridge-and-decomposition.md)

Next, compare separately loaded **minimal full pipelines**. Both must
use a single resident aggregate return row. Pair the optimized native
one-P control against the best uniform exact grouped Trace followed by
the same one-P suffix. Build the suffix-only evaluator without unused
native bridge or redundant Trace keys where semantics allow. Keep
the same 128-slot application and two-cycle gate, and measure the entire
online run, scratch and residency in separate workers. This resolves
whether the isolated improvements survive mixed-basis deployment
accounting before changing any further stage.

## Reproduce the main evidence

The Trace confirmation was compiled at `fbea975` using the frozen
protocol `3af82ee`. The repeat return lazy control is recorded at
`81f34a7` after integrating the isolated worktree. The 128-slot signal
is deterministic in the Go harness, while each row and encryption uses
system entropy. Full-ring labs are opt-in.

~~~sh
cd experiments/ckks
GOMAXPROCS=2 GOMEMLIMIT=7700MiB MOLLU_TRACE_REPORT=/tmp/batch-014-trace.json \
  go test -p=2 -timeout=8m -run '^TestControlledTraceFull$' -count=1 -v .
GOMAXPROCS=2 GOMEMLIMIT=7700MiB MOLLU_TRACE_PLAN_REPORT=/tmp/batch-014-plans.json \
  go test -p=2 -timeout=4m -run '^TestTracePlanSample$' -count=1 -v .
GOMAXPROCS=2 GOMEMLIMIT=768MiB MOLLU_SPARSE_RETURN_REPORT=/tmp/batch-014-return.json \
  go test -p=2 -timeout=3m -run '^TestSparseReturnDeploymentReference$' -count=1 -v .
cd ../..
python3 experiments/replay_batch014_review.py --trace benchmarks/batch-014-trace-confirmation-m1-max.json
python3 -m experiments.trace_planning --trace benchmarks/batch-014-trace-pilot-m1-max.json
python3 -m experiments.trace_transcript
~~~

[Independent review and stable replays](../reviews/batch-014-independent.md)
