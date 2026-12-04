# B324–B325 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed on the
clean integrated source `f96b6474699cac4a307032f4c79a3983c8285853`.
The runs used Apple M1 Max, macOS 27.2.1 ARM64, Lean v4.29.1,
Go 1.25.2, Lattigo v6.2.0 and Python 3.12.10. The cooperative
verification lease was `b72b2591-7767-4b82-b411-3d6266e8d062`.
No candidate-native timing was run in these batches.

| Check | Result |
| --- | --- |
| Exact precision, pricing and headwise replays | The primary and independent B324–B325 checks reproduced. The nine-table B182 public Prune replay also reproduced separately. |
| Standalone B324 split-dot proof | Lean accepted the capacity statement with `propext`, `Classical.choice` and `Quot.sound`. |
| Integrated Lean and interfaces | The existing library replays, theorem interfaces, candidate links and axiom policy passed. |
| Python and Go | All 118 Python tests and both Go packages passed. |
| Nanoda | 34,855 declarations in the accepted library checked without error. The standalone capacity proof is checked separately by Lean. |

The local gate logs under `.check/b324-b325-final/` have SHA-256
`97869b4179e7de25bba47f76e28ec168e5cd5e31169d739f8c92ba8c5cb500ce`
for `verify.log` and
`9cf629a934438c86a6aeda41ad370b79e8c85f96da9248de41098dc4a46d243b`
for `nanoda.log`.
[Precision review](batch-324-independent.md) ·
[Headwise review](batch-325-independent.md) ·
[Decisions](../decisions/batches-324-325.md)
