# Verification for Batch 291

`tools/verify.sh` and `tools/check-independent.sh` both
exited zero on integrated source
[`b99a310`](https://github.com/RandomAccessMachines/mollu/commit/b99a310a934a9fca7e6d7f1a27a5aa8fb89ec09f).
The local macOS 27.2.1 ARM64 run used Lean 4.29.1,
Go 1.25.2, Python 3.12.10, NumPy 2.3.5 and Lattigo v6.2.0.
The theorem interface and axiom checks passed. All 95 Python
unit tests and both Go packages completed. Nanoda checked
34,803 declarations without errors.

The new B291 replay uses public exact integer and directed
interval analysis. Its exact rejection and independently
reconstructed counterfactual on the stored powers are
documented separately. The batch issued no keys and made
no new native timing or precision observation.
[B291 replay and reproduction](../batches/291-compact-factor.md) ·
[Independent review](batch-291-independent.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `80fdce7ef5f1c1ff5a1ab2af4cf6b25ea1523864fc1a57ef9127b5626980a281` |
| `check-independent.sh` | `7e68f59d4e38ef3c82941ac11ee148651a139ae2de385ac44086958bda499b4d` |
