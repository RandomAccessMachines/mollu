# Collaborative research operations

Mollu owns the joint research backlog in [agenda.md](agenda.md).
[Continuation](continuation.md) records the current technical
frontier. The [candidate registry](candidates.json),
[assumption registry](assumptions.json), batch specifications,
decisions, raw receipts and independent reviews are the evidence
store. Link Prune's existing references. Keep the exact Prune
revision and workload with each adopted baseline, and reconcile
changed proofs, parameters and references before importing code.
The [first coordination handoffs](handoffs/collaborative-launch.md)
and [attention successor handoffs](handoffs/attention-successor.md)
show how assignments advance through these records.

## Role instructions

| Role | Responsibility and starting point |
| --- | --- |
| Discovery | Propose a mathematical intervention with a baseline, constructive case and falsifier. Use `fhe-research`, `fhe-algorithm-discovery`, `fhe-proof-development` and exact reference models. Explore CKKS, BGV, hybrid, other schemes, model reformulations and changed architectural assumptions. |
| Optimization | Keep ordinary CKKS strong while pricing competing candidates. Use `fhe-benchmarking` for actual basis, scale, layouts, refresh, key caps, RNS/kernel work and memory movement. Specify model, CPU, GPU build and GPU runtime evidence separately. |
| Verification | Use `fhe-independent-review` and `fhe-cryptanalysis` to look for counterexamples. Recheck proof meaning, kernel and independent checker, quantization, security exposures, differential execution and benchmark provenance. The implementer supplies evidence. A separate reviewer weighs it. |
| Integration | Define a reusable contract, then exercise it through the shared execution engine, compiler, CPU/CUDA backend, SDK adapter and actual successor where applicable. Preserve the existing implementation as a callable comparison until the new contract earns promotion. Use `manage-agents` for worktrees and acceptance. |
| Research Director | Maintain one priority list, launch bounded assignments in parallel, arbitrate discrepancies, and integrate the independently supported result. Allocate compute by information gain and downstream impact. Record rejected paths and the reason for direction changes. |
| Resource Scheduler | Start or queue foreground builds, calibration, estimation, correctness, verification and timed jobs through the common local allocator. Use Herdr for human/agent coordination and Prune's existing GPU runner for device-test telemetry. The allocator needs no standing process. |

Roles are responsibilities assigned per batch. Reuse a suitable
worker or delegate a separate specialized task. Record one owning
writer per editable surface and pin its branch to an exact base.
Use Git worktrees for overlapping implementations. Use a fresh
reference implementation when independence adds evidence. Workers
can ask each other questions directly in the native agent team or
at verified Herdr pane targets. The Director reconciles the
resulting evidence and controls authorized publication.

## Handoff and reconciliation

Put a handoff beside the existing batch, review, or decision. Use
`research/handoffs/` for cross-track coordination that spans those
records. Include the handoff state `assigned`, `evidence`,
`reviewed`, `integrated`, `rejected`, or `blocked`. For a substantive
handoff record all of the following.

- Sender, requested recipient and ownership boundaries, exact base
  revision and worker revision or immutable artifact.
- Hypothesis or bottleneck, workload and strongest credible control.
- Mathematical scope, theorem and proof status, exact moduli,
  distributions, layout, precision and security assumptions as relevant.
- Reproduction commands, raw measurements, counterexamples and
  artifact paths. Include resource conditions and failed checks.
- Limitations, requested next action, acceptance or rejection gate,
  and who can independently review it.

Assign a bounded check with one owner and a separate reviewer before
substantial work. Link the handoff from the active agenda row so
another role can take over from evidence and source rather than
terminal history. Once the evidence is ready, send the exact artifact
and next gate directly to the affected role. The receiving role
acknowledges the boundary and records a disposition, including any
mismatch that changes the sender's next experiment. Keep this exchange
in the same handoff. A refutation can move an
assignment straight from evidence to a reviewed rejection and open a
different question in parallel. Review the landed source and its
receipts before marking a result integrated. Keep branch ownership in
the handoff and candidate status in the candidate registry.

Pin a Prune control to a public commit for a public reproduction.
Handoff records can identify an unpublished dependency as pending.
Retain private progress and binary paths in the local coordination
channel. The Prune owner retains its repository, execution defaults,
and publication decisions. Cross-check the shared execution boundary
before comparing timings on different slot layouts, levels, rings,
or application horizons.

For independently developed alternatives, compare the same input
ownership, output semantics, retained levels, accuracy and exposed
key policy. Normalize or pay conversions explicitly. Reproduce
unexpected differences on the weakest boundary first. Keep
non-equivalent hypotheses and negative witnesses visible. When
evidence conflicts, the Director records why the stronger test
supersedes an earlier result and links its exact revisions. Merge
changes in dependency order into the canonical branch. Verify the
combined diff and landed checks.

## Compute reservations

Both local checkouts can call the same Python tool by absolute path.
It uses a per-host per-user ledger shared across worktrees. Declare
slots, peak RAM, expected scratch volume, and device/VRAM when used.
These values are cooperative capacity declarations. Set job-specific
thread and memory flags explicitly. For example, from Mollu:

```sh
python3 tools/research_resources.py status
python3 tools/research_resources.py run --owner optimization --kind build \
  --cpu 2 --ram-mib 4096 --scratch-mib 512 --wait-seconds 60 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -c -o /tmp/mollu-weighted.test
```

Use `--exclusive` for a performance window. Verify no external
heavy job is expected, agree the exact interval with the Prune lead
and other affected workers, and use the existing execution observer
where supported. Supply `--observer-reservation`, `--window-seconds`,
`--coordination-evidence`, and `--coordination-end-wall-ns` with the
acknowledged hold end in host Unix nanoseconds. Queueing consumes part
of that hold. The allocator refuses to launch if the requested interval
will no longer fit. Request a new acknowledgment before another attempt.
The launched command receives `MOLLU_RESEARCH_RESERVATION` for
`observe_cpu_window.py run`.
Avoid nesting leases inside a reserved command. Correctness
pilots can run concurrently when admission permits. Their timing
stays diagnostic, as does any unsupported measurement without a
complete bound observer. [Bound observer](../experiments/observe_cpu_window.py) ·
[Existing CPU protocol](batches/016-cpu-protocol.md)

For CUDA use `--gpu` and `--vram-mib` with the existing Prune
`tools/cuda-run.sh`. The ledger resolves a UUID and checks the
reported free VRAM. The Prune runner still takes its physical GPU
lock and records telemetry, sanitizer or profiling output. Start
no device run without available hardware. A CUDA build, CPU
simulation or static estimate does not qualify as device evidence.

The foreground wrapper holds the lease while its command runs.
Kernel-released stale leases are removed during admission. A waiting
command exits 75 if its wait runs out. The scratch request is
checked against the chosen filesystem. Preserve provenance and
relevant failures before cleaning the owning worktree's temporary
outputs. Keep unrelated artifacts and sessions.

## Promotion into the library

Research results progress through exact oracle and falsification,
sampled executable contract, independent review, and then candidate
integration. Retain the current CKKS path and the closest viable
scheme-specific comparison. An accepted implementation can be
integrated behind an explicit experimental contract with its
limitations. Production defaults require an independently reviewed
security assessment for the advertised threat model, a numerical
error contract and a deployment policy appropriate to the evidence, plus measured gains
on the complete scope advertised. A faster primitive supplies a
reason to test a complete operator chain. A model claim needs
matched input and weights, usable encrypted outputs, actual
downstream layers, quality and generation metrics, and measured
resource totals.

For an application handoff, give Integration the checkpoint and
boundary tensors, ciphertext encoding, slot map, scales and levels,
key dependencies, and the next encrypted consumer's requirements.
Choose the incumbent jointly with Optimization. Verification checks
the shared contract and an independent reference. Integration should
exercise the existing adapter or document where a paid conversion or
backend capability is still needed. Keep that observation available
to Discovery as a falsifier of any claimed pipeline advantage.
