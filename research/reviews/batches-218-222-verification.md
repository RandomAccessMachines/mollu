# Verification for Batches 218–222

The full `tools/verify.sh` and pinned `tools/check-independent.sh`
both exited zero at
[a3fd1c9](https://github.com/RandomAccessMachines/mollu/commit/a3fd1c969c86424a9b48c6de1ebd580c3cd6aeca).
The local host was Apple M1 Max macOS 27.2.1 ARM64 with
Go 1.25.2, Lean 4.29.1 and NumPy 2.3.5. The full gate used
CPython 3.12.0. The seven added exact archive checks also
passed separately under the hosted Python version, 3.12.10,
with NumPy 2.3.5.

The gate replayed the retained theorem interfaces, ran the
axiom audit, both Go modules and the 81 Python unit tests.
The new registered statements use the existing foundational
axiom policy. Nanoda independently checked 33,761 declarations
with zero errors. Interface changes add the strict carry
margin and the two conditional no-wrap residue statements.
Previous registered statements are byte-preserved.
[Integer carry statement](../batches/222-carrier-carry-spec.md) ·
[Residue statements](../batches/218-residual-alignment-spec.md)

The fresh native B219, B220 and B221 executions used separate
commands and ordinary coordinated CPU leases. Their exact
compiled revisions and raw artifacts are in each batch report.
B220's first run stopped at a CRT diagnostic defect and the
corrected run rejected the candidate on precision. B221 passed
the sampled prepared receiver and encrypted skip. Archive
replay checks those findings. No eligible timing window or
local Linux run was part of this cycle.
[B219](../batches/219-small-field-receiver.md) ·
[B220](../batches/220-protected-carrier.md) ·
[B221](../batches/221-split-residual.md) ·
[Decisions](../decisions/batches-218-222.md)
