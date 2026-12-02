# Batches 045–046 local verification

Executed on 2026-12-03 KST on macOS ARM64 with an Apple M1 Max,
Lean 4.29.1, Go 1.25.2, Python 3.12.10 and NumPy 2.3.5.
The research changes build on the exact Batch 044
base commit `c86eb24dc99f30bee4ee43fb34d96b1802974294`.

| Check | Local result |
| --- | --- |
| `LEAN_NUM_THREADS=2 tools/verify.sh` | Passed the Lean build and kernel replay, axiom and interface audits, exact model and artifact replays, 66 Python tests, and the CKKS and quantized Go suites. |
| `LEAN_NUM_THREADS=2 tools/check-independent.sh` | Passed with 32,118 declarations checked by pinned nanoda. |
| Theorem interface comparison | Adds the three frozen `Mollu.TraceContinuation` interfaces. All previous interfaces match. |

The phase projection and contraction depend on `Quot.sound`
and `propext`. The full-secret restriction theorem is
axiom-free. The optional CPU measurement commands and their
raw receipts are recorded with each decision. The full local
verification replays the receipts and executes the enabled
correctness checks.
[Frozen phase claims](../batches/045-traced-continuation.md) ·
[Batch 045 decision](../decisions/batch-045.md) ·
[Batch 046 decision](../decisions/batch-046.md)
