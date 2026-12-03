# Verification for Batches 230–232

Both `tools/verify.sh` and `tools/check-independent.sh` exited
zero at [e48651d](https://github.com/RandomAccessMachines/mollu/commit/e48651d996b5046002819c4322319a080f690906).
They ran on Apple M1 Max macOS 27.2.1 ARM64 with Lean 4.29.1,
Go 1.25.2 and CPython 3.12.10 with NumPy 2.3.5. The gate
replayed the Lean library, checked the theorem interfaces and
axiom inventory, verified the added exact archives, passed
all 81 Python tests and ran both Go module suites. The pinned
Nanoda check processed 33,766 declarations without error.
These three batches do not change the registered Lean interfaces.
[Previous formal changes](batches-223-229-verification.md)

B232 also reran the full checkpoint-based scan and matched the
committed receipt byte for byte. The independent reviewer used
a separate head-two calculation on the pinned checkpoint.
The portable gate checks 656 archived counterexamples, including
their exact guard intervals and signed code differences, without
that external checkpoint. Altering a published F20 operand, a
signed word or a source hash made the portable check fail.
[Checkpoint command and archive](../batches/232-full-head-holdout.md#replay) ·
[Independent review](batch-232-independent.md)

B230 and B231 ran exact integer and structural models. The guards
and workload sizes for the native successor remain separate.
This verification used ordinary local CPU allocations and
includes no timed campaign or local Linux execution.
[B230 review](batch-230-independent.md) · [B231 review](batch-231-independent.md) ·
[Decisions](../decisions/batches-230-232.md)
