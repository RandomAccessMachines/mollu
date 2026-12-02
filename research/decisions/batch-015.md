# Batch 015 decisions · two-cycle refresh and projection

## Comparison and starting evidence

Mollu started clean at `f84206694ab8c7b249b0f234cdc06ac77700c9f0`.
Both hosted matrix jobs passed on that head. Prune began on clean
`0459df852a094d827ea2e63e2bbabb1211dd5552`. The independent replay
confirmed the 28.08% paired saving for compact asymmetric return
against the strengthened original-bank return and the 14.45% Trace
saving for contiguous grouped against same-basis exact singleton.
One-prime compact return remained the faster return-only comparator.
Those measurements retain their original scopes. [Batch 014 replay and source audit](../reviews/batch-015-independent.md) · [Starting hosted verification](https://github.com/RandomAccessMachines/mollu/actions/runs/46767223449)

The layout pilot compiled `3f3103c43d8d8978d8b4c0e06fdbefa872d84d18`.
Across four paired observations in two new key blocks, indexed divided
by contiguous had median 1.000748 and range 0.998489–1.001761. Both
layouts passed downstream projection on both draws. The frozen tie
rule advanced indexed. Its lower public product-sum bound did not
give lower sampled complex projection error. The confirmatory
comparison keeps that layout fixed. [Pilot rule](../batches/015-layout-selection.md) · [Raw pilot](../../benchmarks/batch-015-layout-pilot-m1-max.json)

## Measurement isolation

The first confirmation attempt passed its executable ciphertext and
manifest checks. A separate checkpoint calibration occupied the
shared host during the run, so its timing is diagnostic. The first
monitored repeat also passed the executable gates. The observer
recorded a brief external Go compilation at 09:02:32 KST, so that
repeat also missed the timing isolation requirement. Both artifacts
are retained. A third attempted window ended early after the reviewer
observed Prune's active Sage run and the observer sampled an unrelated
calibration test. The fixed conditions and thresholds still apply.
The observer checks sampled process activity and supplements the
shared reservation. [First overlap](../../benchmarks/batch-015-overlap-evidence.txt) · [First diagnostic data](../../benchmarks/batch-015-pipeline-overlap-m1-max.json) · [Monitored overlap](../../benchmarks/batch-015-build-overlap-window.json) · [Second diagnostic data](../../benchmarks/batch-015-pipeline-build-overlap-m1-max.json) · [Aborted window](../../benchmarks/batch-015-aborted-window.json)

## Pipeline evidence and decision

The layout and full-ring runs used an Apple M1 Max, 64 GiB,
macOS 27.2.1 build 26B131, ARM64, Go 1.25.2 and Lattigo v6.2.0.
The full runs used `5e477b65fdaf2046b27feca81e8e19a42e4f8131`,
fresh cryptographic draws and the declared fixture IDs
`1600+10*draw+index`. Each attempt had four independent key draws,
two varied timed inputs per draw and one disjoint warmup case.
The grouped arm uses P0P1 for aggregate return and Trace. The native
arm uses P0, one resident aggregate and native in-place Trace.
Both share the one-P suffix and projection at the same contract.
[Protocol and command](../batches/015-full-pipeline.md)

| Diagnostic window | Median online native / grouped | Paired grouped/native med. (IQR) | Median paired difference | Passing pairs |
| --- | --- | --- | --- | --- |
| Checkpoint calibration overlap | 8.452 / 8.204 s | 0.962330 (0.957397–0.968488) | −316.5 ms | 8 of 8 |
| Brief Go build overlap | 8.493 / 8.173 s | 0.962053 (0.959129–0.965485) | −323.0 ms | 8 of 8 |

IQRs describe the observations. Key draws are the sampling units.
The second window's order-stratum medians were 0.96145 when native
led and 0.96312 when grouped led. Its four per-key medians were
0.95773, 0.95897, 0.96475 and 0.96994. Trace was the only material
measured time saving, about 359 ms per two-cycle sample in the
second window. Aggregate return cost about 9.5 ms more. The changes
in the shared numerical suffix are measured as stage deltas and
remain subject to the overlapping CPU work. Both campaigns returned
both projected ciphertexts at level 2 and scale 2^31, with maximum
complex absolute error at most 1.078e−6 under the 2e−4 gate.
Stable paired directions justify an isolated rerun. They do not
decide the preregistered 5% practical target.
[Per-key, order, stage, error and allocation data](../../benchmarks/batch-015-pipeline-diagnostic-review.json)

The full one-P deployment loads 3,988 MiB of key coefficients.
The two-P grouped deployment loads 4,001.5 MiB. The post-GC key
heap deltas in the second window were about 3,987 and 4,001 MiB.
The process high-water marks through both timed evaluations were
5,271 and 5,332 MiB, respectively. They include preparation and
warmup, and precede output serialization. The extra grouped
Trace residue scratch is 48.25 MiB, alongside 23 MiB asymmetric
return scratch versus 22.25 MiB for native return. The warmed
heap includes native evaluator buffers that are shared across
stages. The raw manifests record physical loaded coefficient
arrays, serialized bytes, per-material issuance and aggregation,
and separately attributed key loading and public preparation.
P0 repack plus StC retain Galois key 15873, so seven grouped keys
can replace only six native entries. Under the same full-prefix
and product-cap conditions, that forces the 13.5 MiB penalty.
Retain this negative memory result independently of runtime.
[Storage derivation](../constructions/minimal-refresh-pipeline.md#full-prefix-key-storage-restriction) · [Exact generated receipts](../../benchmarks/batch-015-pipeline-build-overlap-m1-max.json)

## Bounded same-return follow-up

The small isolated-worker regression compares native Trace to grouped
Trace at N=256 with the same realized one-P compact return in both
manifests. Both paths pass the two-cycle ciphertext gate, including
pairing and chaining. This checks the Q-only handoff and sharing path
for the crossed configuration. The full-ring crossed test remains
pending an exclusive window. Its purpose is to check continued
whole-workload feasibility and timing with a common realized return.
A different key block cannot isolate the change in return error from
one auxiliary basis to the other. The crossed path still has a 13
MiB modeled full-prefix coefficient penalty from Trace dependencies.
[Portable crossed fixture](../../experiments/ckks/minimal_pipeline_campaign_test.go) · [Continuation](../continuation.md)

## Mathematical and implementation disposition

Keep the specialized one-row return and suffix adapter as tested
experimental primitives. The integer theorem establishes divisibility
and retained-basis phase congruence for the coefficient-lifted
accumulator and its chosen component residues. It uses explicit
negacyclic multiplication. The frozen interface received independent
review. A nonzero wrapped witness exercises both the sign convention
and a nontrivial exact quotient. Sampling and Go array refinement
remain separate. [Frozen theorem](../batches/015-sparse-return-lowering-spec.md) · [Proof](../../Mollu/SparseReturnLowering.lean) · [Correspondence and security](../constructions/minimal-refresh-pipeline.md)

Preserve the Batch 014 staged-plan result as a conditional
coefficient-model finding. Keep the simplified direct contrast in
shared-error comparisons and postpone generalized secret-basis
implementation until an exact oracle beats optimized lazy placement,
automorphism rewriting and common-subexpression elimination.

Prune coordination used a read-only Codex review through Herdr in its
workspace. Identity coordinates remain the default. This work
transfers only after an actual Prune pipeline compares two refresh
and projection cycles at the useful packed layout and downstream
level contract. A discriminating application trial would include a
nonlinear consumer and an encrypted K/V write and reread at the
held-out Stories260K checkpoint. It must preserve feature and cache
layout, pass Prune's precision gates, and account for the released
joint transcript. The current Mollu projection experiment supplies
no Prune deployment decision. [Prune checkpoint evidence](https://github.com/RandomAccessMachines/prune-fhe/blob/0459df852a094d827ea2e63e2bbabb1211dd5552/research/checkpoint-attention-coordinates.md) · [Prune agenda](https://github.com/RandomAccessMachines/prune-fhe/blob/0459df852a094d827ea2e63e2bbabb1211dd5552/research/agenda.md)

## Verification

Local Lean, audit, nanoda, Python, default Go and Ubuntu ARM64
correctness checks passed. The isolated timing gate is still open.
The next experiment is the unchanged fresh four-draw confirmation,
with a reservation that excludes both timed and compute-heavy
Prune jobs. The same-realized-P0-return follow-up and overlap-driven
Trace schedule stay separately scoped.
[Verification record](../reviews/batch-015-verification.md) · [Executable continuation](../continuation.md)
