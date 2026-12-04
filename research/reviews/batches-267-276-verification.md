# Verification for Batches 267–276

`tools/verify.sh` and `tools/check-independent.sh` both exited
zero at integrated source
[`56f96d2`](https://github.com/RandomAccessMachines/mollu/commit/56f96d2881445859af3076303cbd42368c3315c6).
The cooperative verification reservation was
`ad278bb4-990f-4ef3-a504-19f546ce812c`. The host used macOS
27.2.1 ARM64, Go 1.25.2, Lean 4.29.1, Python 3.12.10 and
NumPy 2.3.5. The Lean kernel replay, axiom and interface audits,
93 Python tests, both Go packages, and the added archived
replays passed. Nanoda checked 34,802 declarations without
errors. The theorem snapshot adds the frozen sparse midpoint
statement. Its admitted axiom set uses the existing policy.
[Formal theorem and definitions](../batches/276-sparse-midpoint.md)

The full gate's Go invocations compile the opt-in research
experiments. The individual native evidence records identify
the separate encrypted executions and experimental failures.
No eligible full-normalization performance experiment ran.
[Native H32](../batches/276-sparse-bridge-native.md) ·
[Independent H32 replay](batch-276-independent.md) ·
[Current decisions](../decisions/batches-267-276.md)

The log SHA-256 hashes are
`b97f6c97ff8a741107e2e100008854e2727da36b2ba5bea9e0fa01406b48ceb4`
for `verify.sh` and
`bcee0e37edc80d31a4f644992ede40f4f09ac5f2b6746943645b32f52c174c2c`
for the independent kernel check.
