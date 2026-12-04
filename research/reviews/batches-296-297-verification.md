# Verification for Batches 296–297

Both `tools/verify.sh` and `tools/check-independent.sh`
exited zero on the integrated source
[`51c0238`](https://github.com/RandomAccessMachines/mollu/commit/51c0238034f163f941f0c05ade15aceda436e813).
The run used macOS ARM64, Lean 4.29.1, Go 1.25.2 and
Python 3.12.10. The theorem interface and axiom checks,
all 95 Python tests, both Go packages and the exact
B296 and B297 replays passed. Nanoda checked 34,834
declarations without errors. B296 and B297 are exact
public experiments with independent reviews. They
contain no new masked accuracy or timing comparison.
[B296 review](batch-296-independent.md) ·
[B297 review](batch-297-independent.md) ·
[B295 formal and native checks](batches-293-295-verification.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `f6eb9f2b1a12f6592f7cb6d340e2b5b442e3e16f88e6850347bc275aa51ff9c4` |
| `check-independent.sh` | `b1d40bf53b364023e568bac7f41b379542a9f879c9a3c0174d7cb2e2ce5729a7` |
