# Verification for Batches 207–209

`tools/verify.sh` and `tools/check-independent.sh` both exited zero
at `1801349` on the Apple M1 Max with macOS 27.2.1 ARM64, Go 1.25.2,
Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5. [Tested integration source](https://github.com/RandomAccessMachines/mollu/commit/1801349)

| Check | Result |
| --- | --- |
| Lean build, replay, axiom audit and interface check | Passed with the existing interfaces. B208 uses the established centered-decoding theorem under its stated assumptions. |
| Exact and native artifact replays | Passed, including the B207 receiver failure, B208 clear controls, and B209 receipt and completion binding. |
| Python and Go | 77 Python unit tests and both Go suites passed. |
| Pinned Nanoda | Independently checked 33,730 declarations with no errors. |

The eight deterministic no-key receiver comparisons also ran on the
integration source with the trial fixtures enabled. Their outputs
match the archived preflight apart from the newly compiled executable's
hash. B207 and B209 each used a separate full-ring encrypted draw.
B207 stopped at the first scale mismatch and B209 passed the complete
sampled contract. The standard gate replays their receipts and compiles
the experiment. The native reproduction commands are in the batch
reports. [B207 review](batch-207-independent.md) ·
[B208 review](batch-208-independent.md) · [B209 review](batch-209-independent.md)

Both hosted jobs passed at the earlier B200–202 checkpoint `ed1364d`.
[Hosted verification for `ed1364d`](https://github.com/RandomAccessMachines/mollu/actions/runs/47157617113)
