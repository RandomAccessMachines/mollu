# Verification of Batches 148–153

The full local gate and pinned standalone checker passed
on an Apple M1 Max with macOS 27.2.1 arm64, Lean 4.29.1,
Go 1.25.2, Lattigo 6.2.0, Python 3.12.10 and NumPy 2.3.5.
The gate includes axiom and interface checks, all 67
Python tests, both Go suites, and the new grid and
native receipt replays. The accepted snapshot adds four
character theorems and preserves the previous interfaces.
Nanoda checked 33,491 declarations with the existing
foundational axiom policy.

The opt-in native pilots and two balanced campaigns ran
separately on the same host. The targeted Go second-row
pull check passes all 16,384 coordinates. The recorded
negative experiments are deliberately rejected by their
native accuracy gates. Exact replay reconstructs the
superseded B149 issuer expression and the observed
weighted stage mismatches. The B151 and B152 full grids
used CPython 3.12.0 with NumPy 2.3.5. The local full gate
replays their archived witnesses.

```sh
export PATH="$PWD/.check/b023/python/bin:$PATH"
export LEAN_NUM_THREADS=2
tools/verify.sh
tools/check-independent.sh
```

[Layouts, diagnostics and reproduction](../batches/150-character-affine.md#reproduction) ·
[F30 finite scan](../batches/152-round-free-f30-grid.md) ·
[F30 native commands](../batches/153-encrypted-round-free-character.md#reproduction)
