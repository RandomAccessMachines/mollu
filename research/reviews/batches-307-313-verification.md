# Batches 307–313 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` both exited
successfully at `83c4e70c141e4d864213c9c0dcd4f026e4f51dc2`.
The run used Apple M1 Max, macOS 27.2.1 ARM64, Lean v4.29.1,
Go 1.25.2, Lattigo 6.2.0 and Python 3.12.10. The ordinary
verification lease was `b5652f7f-add6-43ec-a0b9-8e3c7296ab65`.
The publication history preserves the original compiled H47
ancestry with the same verified tree. The README and this record
are the final publication edits.

| Check | Locally executed outcome |
| --- | --- |
| Lean replay, theorem interfaces and axiom audit | Passed, including the new finite-field uniqueness theorem and the conditional ideal CI mean obstruction |
| Exact arithmetic and bound observation replays | Passed for B307–313, including the first eligible B313 timing record and all three actual frames |
| Python and Go regressions | 109 Python tests and both Go experiment packages passed |
| Standalone Nanoda | 34,855 declarations checked with zero errors and the allowed `propext`, `Quot.sound` and `Classical.choice` axioms |

The B307–312 native qualification and diagnostic runs and the
eligible B313 CPU run took place before this integration gate.
The gate verifies their captured receipts. The distinct theorem
and executable claims are scoped by the individual reviews.
[B307 review](batch-307-independent.md) ·
[B308–309 review](batch-308-309-independent.md) ·
[B310–311 review](batch-310-311-independent.md) ·
[B312 review](batch-312-independent.md) ·
[B313 review](batch-313-independent.md)

The local gate log SHA-256 is
`17800f76ed2f939dfd7ad0f749ae8a0dfd398889121d676365c3670523e13525`.
The independent check log SHA-256 is
`c642ee3f52b89f7f720c150be576c96aeee778f4e9ecbb90ec5d0b755500a60b`.
Logs are under `.check/b313-final/`.
[Toolchain and reproduction](batches-298-301-verification.md)
