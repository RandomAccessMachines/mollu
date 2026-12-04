# B302–304 · Integrated verification

Both `tools/verify.sh` and `tools/check-independent.sh` exited
successfully at `d76f929a43202db9224411759f14033b835c633f` under
local verification lease `9bb74f37-1090-4588-b0f6-47b8c1aeb4c8`.
The environment was macOS 27.2.1 ARM64, Lean v4.29.1,
Go 1.25.2, Lattigo v6.2.0 and Python 3.12.10. The full gate
checked 249 registered theorems and audited 886 declarations.
All 100 Python unit tests and both Go experiment suites passed.
The standalone Nanoda check processed 34,849 declarations with
zero errors and only `propext`, `Quot.sound`, `Classical.choice`.

The full gate replayed the B302 and B303 numerical receipts and
reproduced B304's terminal CI precision refusal from the bound
artifact. Separate native runs produced those receipts. B304's
two failed complex scores and zero complete timing pairs remain
the experimental result. The blocked timing-eligibility command
was separately exercised by independent review.
[B302 review](batch-302-independent.md) ·
[B303 review](batch-303-independent.md) ·
[B304 review](batch-304-independent.md)

The full gate log SHA-256 is
`d419a1affbb03bf5fdfd33dbb822d9e968ee9eca2216952c49f2773c6f433cf8`.
The independent kernel log SHA-256 is
`fe40d59a39e16a41224772fd4e7bc265ecfb945b8b5383222382e74173486374`.
The local logs are in `.check/b302-304-final/`. Commands and
versions follow the [preceding verification record](batches-298-301-verification.md).
