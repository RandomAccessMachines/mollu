# Verification of Batches 145–147

The full local gate and pinned standalone checker passed
on macOS 27.2.1 arm64 with Lean 4.29.1, Go 1.25.2,
Lattigo 6.2.0, Python 3.12.10 and NumPy 2.3.5.
`tools/verify.sh` replayed the Lean library, checked the
statement and axiom snapshots, ran 67 Python tests and
both Go packages, and replayed the new batch artifacts.
Every previous registered statement remains unchanged.
The independent export checked 33,364 declarations with
nanoda under the existing foundational axiom policy.

Targeted negative mutations to B145's table hash, key
closure, accumulator scale, precision value and order
were each rejected. The opt-in B145 pilot and six-block
campaign were run separately. B147's fixed full scan used
CPython 3.12.0 and NumPy 2.3.5. The full gate performs a
lightweight B147 witness replay and retains that scan's
failure. No Linux execution was run locally.

```sh
export PATH="$PWD/.check/b023/python/bin:$PATH"
export LEAN_NUM_THREADS=2
tools/verify.sh
tools/check-independent.sh
```

[B145 raw and commands](../batches/145-encrypted-affine-cut.md) ·
[B146 proof and reproduction](../batches/146-raw-selector-depth.md) ·
[B147 full scan commands](../batches/147-round-free-affine-ingress.md)
