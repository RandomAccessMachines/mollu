# Batches 314–316 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed at
`ec0cb5ed22f90eabbcd7cb7a88e091cb3d6b7259` on Apple M1 Max
macOS 27.2.1 ARM64, with Lean v4.29.1, Go 1.25.2, Lattigo 6.2.0,
and Python 3.12.10. The cooperative verification lease was
`6f940819-acd7-4a2d-9441-e42ae9d1486f`. The publication adds this
verification record after checking the source and evidence.

| Executed checks | Outcome |
| --- | --- |
| Lean replay, axiom audit and theorem interface snapshot | Passed |
| B314 security geometry, B315 refusal and B316 native archive replay | Passed |
| Python and Go suites | 109 Python tests and both Go packages passed |
| Standalone Nanoda | 34,855 declarations checked without errors, with `propext`, `Quot.sound` and `Classical.choice` |

The new native evidence consists of separate correctness runs.
No external security estimator was executed on these profiles.
The integrated gate replays the captured phases and records.
[B314 exposure audit](batch-314-security-source-audit.md) ·
[B315 independent replay](batch-315-independent.md) ·
[B316 independent replay](batch-316-independent.md)

The local verification log SHA-256 is
`52c50e0090d56692f392149804e557c169e7ef7bb54d23de72613da44aefe960`.
The independent check SHA-256 is
`0df02aeb9fcb92fb9d2bb1d058f179300783da73fc8267c3ca94b0c1b3a65419`.
Logs are under `.check/b316-final/`.
