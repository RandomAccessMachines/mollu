# Verification for Batches 242–249

`tools/verify.sh` and `tools/check-independent.sh` both exited
zero for [integrated source 5fb1497](https://github.com/RandomAccessMachines/mollu/commit/5fb1497d71c63f7d6968e9acd0b39ac80b88177a).
The local host was Apple M1 Max on macOS 27.2.1 ARM64 with Lean
4.29.1, Go 1.25.2, CPython 3.12.10 and NumPy 2.3.5. The gate
checked 86 Python tests, both Go experiment modules, the frozen
theorem-interface snapshot, the axiom inventory and the exact
and native-receipt replays. The B235 replay used its pinned local
BatchBoot archive. The independent Nanoda gate reported 33,767
checked declarations with no errors. The new feature-coordinate
lemma depends on `propext` and keeps the earlier interfaces and
trust policy. [Theorem statement](../batches/249-feature-readout-spec.md) ·
[Full interface snapshot](../theorem-statements.txt)

Native receipt replays and fresh encrypted executions are separate.
B243 has the only eligible timing campaign among these batches.
Native B244, B246, B247 and B249 provide the frozen experimental
accuracy, phase and byte evidence documented in their own receipts.
B245 and B248 use exact public computation.
[Classifier review](batch-243-independent.md) ·
[Prepared layout and modular decisions](../decisions/batches-244-248.md) ·
[RMS continuation review](batch-249-independent.md)

The local verification output SHA-256 is
`edc8bf9c938fa17046f2be5a19424d5872805754d6ba2c47454940bfe5cc4e88`.
The independent gate output SHA-256 is
`ab7478635773fac008667e5a5394496b584f82b1a36cbe472fa541bf92188552`.
These are local execution records.

```sh
MOLLU_BATCHBOOT_ARCHIVE="$PWD/.check/b037/batchBoot.zip" bash tools/verify.sh
bash tools/check-independent.sh
```

## Research handoffs

| From → to | Evidence and next criterion |
| --- | --- |
| Optimization → Integration | The eligible B243 first-request campaign charges fresh client setup on preloaded public plans. Measuring the first request with public-plan construction charged remains open. Keep the optimized CKKS control available. [Protocol and receipts](../batches/243-fresh-client-transaction.md) |
| Discovery → Verification | B245 and B248 provide exact phase-wrap counterexamples to broader promotion of their sampled or public accuracy. Preserve their assumptions and keep any new candidate subject to the same finite model or a separately frozen one. [B245 review](batch-245-independent.md) · [B248 review](batch-248-independent.md) |
| Integration → Discovery | B249 accepts a live degree-one residual and encrypted RMS energy with no intermediate client readout. Charge the next alternative's evaluator-side reduction and both comparable states, including its realized keys and any CRT. [Boundary and reproduction](../batches/249-ckks-rms-energy.md) |
| Resource Scheduler → Prune and Mollu | B243 ran in the acknowledged Prune hold with a bound observer and released its reservation. The later accuracy and replay jobs used ordinary CPU allocations. Prune's compiler default remains governed by the reconciled B182 trace. [Prune handoff](../handoffs/compact-attention-and-ckks.md) |
