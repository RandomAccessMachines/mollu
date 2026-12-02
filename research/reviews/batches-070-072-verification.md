# Local verification for Batches 070–072

The complete `tools/verify.sh` passed on Apple M1 Max, Darwin ARM64
27.2.1, Go 1.25.2, Lean 4.29.1, and CPython 3.12.10 with NumPy 2.3.5.
The gate built and replayed the Lean library, checked the axiom
registry and frozen interfaces, and ran the Lean witnesses, archive
replays, 66 Python tests and both Go suites. The frozen interface diff
adds exactly the three registered statements for the striped anchor,
stride-33 residue, and doubling fold. The axiom audit found only the
listed foundational axioms in those proofs.
[Repository gate](../../tools/verify.sh) · [Frozen interfaces](../theorem-statements.txt) · [Wrapped and parity witnesses](../../experiments/ReferenceStripedFFN.lean)

The pinned `tools/check-independent.sh` completed on the same host.
Nanoda checked 32,515 declarations in the proof dependency closure
with zero errors. [Independent kernel script](../../tools/check-independent.sh)

The public screens reran under the pinned NumPy environment and
matched both archived files on this host. The Batch 070 and Batch 072
opt-in Go commands each ran one 32-row qualification and one 10-block
paired timing campaign. Both replay summaries independently match
the traced input pairs, accuracy gates, live source digests, public
moduli, serialized key bytes and diagnostic process receipts.
The fresh encrypted campaigns were local shared-host measurements.
[Public and encrypted reproduction](../decisions/batches-070-072.md#reproduction) · [Batch 070 review](batch-070-independent.md) · [Batch 072 review](batch-072-independent.md)
