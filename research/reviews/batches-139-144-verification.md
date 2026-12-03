# Verification of Batches 139–144

The full local gate and standalone kernel audit passed
on macOS 27.2.1 arm64, Apple M1 Max, with Lean 4.29.1,
Go 1.25.2, Lattigo 6.2.0, Python 3.12.10 and NumPy 2.3.5.
`tools/verify.sh` checked statement and axiom snapshots,
replayed Lean, ran 67 Python tests and both Go test
packages, and checked the archived native and affine
receipts. `tools/check-independent.sh` checked 32,799
declarations with the pinned nanoda. The batch leaves
registered Lean interfaces unchanged.

```sh
export PATH="$PWD/.check/b023/python/bin:$PATH"
export LEAN_NUM_THREADS=2
tools/verify.sh
tools/check-independent.sh
```

The full gate replays archived native observations.
The commands in the experimental decision reproduce the
encrypted opt-in campaigns separately. B139, B140 and
B142 contain intentional accuracy failures, which the
replay verifies. The full B144 scan uses the pinned
checkpoint. Its lightweight replay checks the published
exact witnesses without the checkpoint. There was no
local Linux execution for this batch.
[Native reproduction](../decisions/batches-139-143.md#reproduction) ·
[Affine reproduction](../batches/144-bin-local-affine-grid.md) ·
[Native review](batches-139-143-independent.md) ·
[Affine review](batch-144-independent.md)
