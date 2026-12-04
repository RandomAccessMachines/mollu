# Verification for Batches 257–259

`tools/verify.sh` and `tools/check-independent.sh` both exited zero
at [integrated source 65a7c14](https://github.com/RandomAccessMachines/mollu/commit/65a7c1436e5190806a03e806b57ccd7f4629780b).
The Apple M1 Max ran macOS 27.2.1 ARM64, Lean 4.29.1, Go 1.25.2,
CPython 3.12.10 and NumPy 2.3.5. The gate checked the added scale
statement and preserved the prior interfaces. It passed the axiom
audit, 91 Python tests, the CKKS and quantized Go suites, the new
exact replays and the existing archived campaigns. Nanoda checked
34,790 declarations without errors. The B235 replay used its
pinned local BatchBoot archive.

B257's two exact implementations reproduced every signed
query failure. B258's replay located the first low fold wrap.
Lean and the independent checker verified the nonsquare
obstruction over the named split field. B259 reproduced the
transparent pass and the separate changed-mask witness at all
three fields. These batches used exact models for their new
energy comparisons. [Decisions and evidence](../decisions/batches-257-259.md)

The local gate output SHA-256 is
`d980f5459edbf40700047c81c86ba8e26dedb2ab761b6814f786b3e5e4230b01`.
The independent gate output SHA-256 is
`441bcfaf9cf5ec63b0a58d7f31c784f9ba00e09c6750ee1f2f0c2f297889d486`.
