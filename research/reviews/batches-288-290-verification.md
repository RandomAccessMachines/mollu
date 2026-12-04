# Verification for Batches 288–290

The full local verification and standalone kernel check both
exited zero at
[`c02b5a7`](https://github.com/RandomAccessMachines/mollu/commit/c02b5a76b72fea6b5f0a657cfe966239e3212316).
The host ran macOS 27.2.1 ARM64, Go 1.25.2, Lean 4.29.1,
Python 3.12.10, NumPy 2.3.5 and Lattigo v6.2.0.
The Lean theorem interface snapshot and axiom audit passed,
95 Python unit tests passed, and both Go packages completed.
Nanoda checked 34,803 declarations without errors. No theorem
interface changed in these three batches.

B289's separate native diagnostic ran the paired
transparent stock and factored paths on one key and input.
The general gate checks its archived result and compiles both
Go implementations. B288 and B290 use exact transparent
reference models. No exclusive timing window ran.
[Native run and reproducer](../batches/289-factor-product.md) ·
[Independent review](batches-289-290-independent.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `50bcd90840ff8b873bddf0dbc53d4862124c858615a5e00c8dda48454ebd9921` |
| `check-independent.sh` | `7e68f59d4e38ef3c82941ac11ee148651a139ae2de385ac44086958bda499b4d` |
