# Mollu FHE research lab

## Scope

Mollu is a CPU-first fundamental cryptography track. The sibling `prune-fhe` project is an implementation baseline. Keep experiments local to Mollu and use sibling sources and fixtures read-only unless the user asks for a change there.

## Integration and publication

- The repository owner granted standing authorization on 2026-12-03 to commit and push completed Mollu batches to `RandomAccessMachines/mollu`, including while the repository is public. Push verified work through the repository's existing branch workflow and check hosted verification for the pushed revision.
- External compute, spending, publication outside this repository, external messages, and destructive cleanup require explicit user approval.

## Research workflow

- Keep batches small enough to falsify a concrete claim and run its available tests. Start with primary sources and record the nearest equivalent construction. Mark novelty provisional.
- Register each candidate in `research/candidates.json`. Freeze theorem targets in a dated specification before working on the proof. Record statement revisions and obtain independent review of the changed claim.
- When available, use separate agent contexts for invention, cryptanalysis, and final review. Give reviewers the intended statement, source revision, assumptions, reproduction commands, and evidence. The inventor supplies evidence. The reviewer assesses scope and validity independently.
- Prefer evidence that changes the research decision. Archive failed domains, counterexamples, and unsuccessful assumptions with enough detail to reproduce them.
- Keep correctness, security games, complexity models, numerical accuracy, and measured performance as separate properties. Include any extra exposure from evaluation keys, decryption, and execution metadata in the relevant security interface.

## Verification rules

- `Mollu.lean` imports the accepted Lean library. Accept complete kernel-checked proofs. Isolate unfinished proofs outside that import tree.
- Use explicit mathematical hypotheses and list them in `research/assumptions.json`. Keep cryptographic assumptions in theorem interfaces when a game is formalized. The accepted build allows only the foundational dependencies listed in the registry.
- Build with the pins in `lean-toolchain` and `lake-manifest.json`. Run `tools/verify.sh` before acceptance. Run `tools/check-independent.sh` when the pinned standalone checker can be built. Inspect axiom changes and verify that the intended theorem still answers the original question.
- Link each accepted theorem and its executable evidence from the registry. Cross-implementation examples check correspondence on sampled inputs. A refinement proof requires a formal relationship between both semantics.

## Experiments

- Use identical workload, modulus, packing, output precision and key exposure for normalized comparisons, or state the differences explicitly. Record which operations are inside the timer.
- Record fixture parameters, repetition counts, and raw measurements. Label modeled work and memory, actual allocations, external results, and future hardware measurements by their units and provenance.
- Keep public choices independent of secret data. Treat secret-dependent execution, output release, and evaluation-key distributions as separate analysis targets.
- Work on CPU using local resources.

Project workflows live under `.agents/skills/`.

## Collaborative execution

- Use [the shared agenda](research/agenda.md) to pick work and [the research operations guide](research/operations.md) to assign and hand it off. Keep source revisions, gate failures and usable next actions in the existing registry, specifications and evidence records.
- Keep Discovery, Optimization, Verification and Integration concurrent where their dependencies permit. Code writers use isolated worktrees. The agent that authored a change does not approve its independent verification.
- Send each role a bounded decision gate and durable evidence link. Record direct cross-role findings and reconcile them against the incumbent before integrating. Pin imported Prune evidence to its available source revision and preserve the sibling's working tree.
- Run heavy local jobs and exclusive timing windows through `tools/research_resources.py`. Continue to coordinate with the Prune FHE lead through Herdr and use the bound observer for eligible measurements. A cooperative lease on its own supplies no timing-eligibility claim.
