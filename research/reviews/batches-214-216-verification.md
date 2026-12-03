# Verification for Batches 214–216

`tools/verify.sh` and `tools/check-independent.sh` both exited
zero at `a2511c61999df1979fee07245f600f4098d24e2b` on Apple M1 Max
macOS 27.2.1 ARM64. The run used Go 1.25.2, Lean 4.29.1, CPython
3.12.10 and the pinned NumPy 2.3.5. [Tested source](https://github.com/RandomAccessMachines/mollu/commit/a2511c61999df1979fee07245f600f4098d24e2b)

| Check | Result |
| --- | --- |
| Lean build, kernel replay, theorem interfaces and axiom audit | Passed. The statement snapshot adds the three frozen theorems and preserves all existing statements. |
| Exact and archived native replays | Passed, including the B214 witnesses, B215 corrected receipt and B216 catalog and independent witness. |
| Python and Go | All 81 Python unit tests and the CKKS and quantized Go suites passed. |
| Pinned Nanoda | Independently checked 33,757 declarations with no errors. |

The separate fixture-enabled native runs executed B214's prepared
qualifier and paired attribution. B215 reused the same archived
B210 key and ciphertext artifacts for both correctness executions.
B216 used exact arithmetic. The full repository gate replays the
records and compiles the native fixtures with the ordinary Go
suites. It does not issue a new B214 or B215 cohort. [B214](../batches/214-delayed-coefficient-fold.md) ·
[B215](../batches/215-common-rms-square.md) ·
[B216](../batches/216-query-crt-head-fold.md)

At the previous pushed head `ff0f9b5`, hosted Ubuntu passed.
The macOS job was cancelled before running any steps. GitHub's
runner annotations report that a hosted runner did not acquire
the job, with a notice about macOS ARM64 capacity. [Previous hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47172908272) ·
[macOS job](https://github.com/RandomAccessMachines/mollu/actions/runs/47172908272/job/144490836214)
