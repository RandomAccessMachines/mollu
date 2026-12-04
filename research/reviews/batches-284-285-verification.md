# Verification for Batches 284–285

The full local verification and independent kernel check
both exited zero on integrated source
[`5fe0bae`](https://github.com/RandomAccessMachines/mollu/commit/5fe0baeae2c12fac472c9ff0c5082c0c3a9fd134).
The gate replayed the 93 Python unit tests, the earlier and
new exact and numerical receipts, both Go packages, the Lean
interface snapshot and the axiom audit. Nanoda reported
34,802 declarations checked without errors. The local
environment was macOS 27.2.1 ARM64, Go 1.25.2, Lean 4.29.1,
Python 3.12.10, NumPy 2.3.5 and Lattigo v6.2.0.

The B285 opt-in native diagnostic ran separately at its
archived source revision. It reports a completed, intentional
numerical rejection of the shortlisted scalar. Neither full
local verification nor archived replay constitutes a rerun
of that opt-in diagnostic.
[B285 source and command](../batches/285-scalar-trace.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `bc5121f59e543ab650ce19a8377d6ec67b6646fe53485968c4d78719c84875b5` |
| `check-independent.sh` | `115cf3c1a63c3ba36d4b3a75cca0d84023dc37c58f03af6b4e11196679e19b6f` |
