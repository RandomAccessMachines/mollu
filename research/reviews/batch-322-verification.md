# Batch 322 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed at
`5e7f67954a5c2a10752ecfe67f96fa7c2c1d2b38` on Apple M1 Max
macOS 27.2.1 ARM64, with Lean v4.29.1, Go 1.25.2, Lattigo 6.2.0,
and Python 3.12.10. The resource lease was
`b970c5d7-16b3-4931-9411-29c623545922`. The publication adds
this verification note and clarifies the documented timing boundary.

| Executed check | Outcome |
| --- | --- |
| Lean replay, axiom audit and preserved theorem signatures | Passed |
| B322 execution and exact summary replay | Eligible, unchanged |
| Python and Go suites | 118 Python tests and both Go packages passed |
| Standalone Nanoda | 34,855 declarations checked without errors, with `propext`, `Quot.sound` and `Classical.choice` |

The exact campaign was separately compiled at
`1995caf47455bc49ba340f18aafca9d852f0dc23`. A pre-measurement
smoke run of that binary passed both masked fixtures on all
three arms. The first started bound campaign passed 36 timed
transactions and 36 warmups. The integrated gate checks the
archived bytes, actual execution record and replay, without
another reserved timing window.
[Campaign](../batches/322-classifier-n8192-live-square.md) ·
[Independent review](batch-322-independent.md)

The full verification log SHA-256 is
`cdb69bb88adf20e5ac02ccb102d7f5f77fd6c816900f5e899a386081f6851bc3`.
The Nanoda log SHA-256 is
`e932ebe5b9aada0814d04b43e7a81b77ada44af87b97c685e53d1fec29fc254a`.
Both local logs are under `.check/b322-final/`.
