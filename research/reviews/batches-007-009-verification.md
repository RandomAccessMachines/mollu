# Local verification record · Batches 007–009

The integrated Apple ARM64 build used Lean 4.29.1, the pinned Mathlib manifest, Go 1.25.2 and Lattigo v6.2.0. `tools/verify.sh`, `tools/check-independent.sh`, `go vet` and `go mod verify` all passed. There are 64 registered theorem signatures and 212 audited project theorem declarations. All 55 earlier signatures are byte-for-byte unchanged. Standalone nanoda checked the exported closure of 19,420 declarations with no errors. The only foundational dependencies allowed by the audit remain `propext`, `Quot.sound` and `Classical.choice`. [Axiom inventory](batches-007-009-axioms.json)

Lean and Python agree on all 16 Pareto replays. The independent polynomial fixture checks 340 prefix phase and lowering cases. The branch witness checks the concrete folded coefficient and energy proof in Lean and regenerates its exact root enumeration JSON. All 18 ordinary Python tests and the final Go suite passed on the host. The final Go binary was separately cross-built for Linux ARM64 and passed the suite in local Ubuntu 24.04 ARM64. The numbers concern mathematical proofs and differential evidence, with Go refinement open.

The N=32768 timed fixtures are opt-in. Batch 007 has 125 rotated timing observations, and the two-36 calibration is untimed. Batch 008 has three paired timing trials. All measurements ran locally on CPU. The current public profile checks do not provide a uniform error or concrete deployment security certificate. [Paired results](../constructions/joint-rns-planning.md)

Hosted CI passed for the previously published checkpoint `07ebd1a`. The new verification evidence is local. [Batch 006 workflow run](https://github.com/RandomAccessMachines/mollu/actions/runs/46709404821)
