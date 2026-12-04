# Batch 323 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed at
`444f7ee418ebaf7568760b6ba9bfaee9874ed82c` on Apple M1 Max
macOS 27.2.1 ARM64, with Lean v4.29.1, Go 1.25.2, Lattigo 6.2.0,
and Python 3.12.10. The verification lease was
`47f27a0c-d2eb-4a73-9ead-72c5595df10e`. The publication adds
this record after checking the source and archival evidence.

| Executed check | Outcome |
| --- | --- |
| B323 anchored energy and independent normalized-output replays | Both exact archives reproduced |
| Standalone `B323Witness.no_common_gain` | Lean accepted the literal witness with `propext`, `Classical.choice` and `Quot.sound` |
| Accepted Lean library, theorem interfaces and Python/Go | Existing interfaces preserved. All 118 Python tests and both Go packages passed |
| Independent Nanoda on the accepted library | 34,855 declarations checked without errors |

The independent numerical replay binds the exact target enclosures
and residual slopes supplied to the standalone Lean statement.
The two B323 counterexamples use public fixture arithmetic. This
batch adds no encrypted timing or security result. The integrated
gate also replayed the eligible B322 comparison.
[Anchor study](../batches/323-anchored-energy.md) ·
[Independent consumer review](batch-323-independent.md) ·
[B322 verification](batch-322-verification.md)

The full verification log SHA-256 is
`a4bf5979adf61441380db721cc56edc3a749e26c91b7406f0c0c42f5b9b6ac06`.
The Nanoda log SHA-256 is
`0df02aeb9fcb92fb9d2bb1d058f179300783da73fc8267c3ca94b0c1b3a65419`.
Both local logs are under `.check/b323-final/`.
