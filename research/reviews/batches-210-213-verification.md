# Verification for Batches 210–213

`tools/verify.sh` and `tools/check-independent.sh` both exited zero at
`27e07879d0a80be9d81cabad18e8e37187409cf4` on an Apple M1 Max with macOS
27.2.1 ARM64, Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.
[Tested integration source](https://github.com/RandomAccessMachines/mollu/commit/27e07879d0a80be9d81cabad18e8e37187409cf4)

| Check | Result |
| --- | --- |
| Lean build, replay, axiom audit and theorem interfaces | Passed. The batches add no Lean theorems or axioms. |
| Research artifact replays | Passed, including the B210 qualification and observation binding, B211 exact screen, and B212–213 signed dual witnesses. |
| Python and Go | 81 Python unit tests and both CKKS and quantized Go suites passed. |
| Pinned Nanoda | Independently checked 33,730 declarations with no errors. |

The B210 qualification and the single timing-eligible campaign used
separately issued full-ring key material. The repository gate replays
those receipts and runs the ordinary Go suites. The actual worker
commands and measurement provenance are in the batch record. B211–213
add exact-model evidence. B212–213 also bound the witness targets to the
pinned Stories260K checkpoint in a separate replay, and independent
review reconstructed the inequalities using rational arithmetic.
[B210 campaign](../batches/210-isolated-first-block.md) ·
[B210 review](batch-210-independent.md) · [B211 review](batch-211-independent.md) ·
[B212–213 review](batches-212-213-independent.md)

The previous pushed commit `a503a791ca4b8245cd89578beba7e7821da9b382`
passed hosted verification on Ubuntu and macOS.
[Hosted verification for `a503a79`](https://github.com/RandomAccessMachines/mollu/actions/runs/47166056457)
