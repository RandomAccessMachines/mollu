# Verification for Batch 292

Both `tools/verify.sh` and `tools/check-independent.sh`
exited zero on the integrated source
[`d5ee772`](https://github.com/RandomAccessMachines/mollu/commit/d5ee772522c12967c06ec4ccd5aff7dfd0cfc99b).
The local macOS ARM64 run used Lean 4.29.1, Go 1.25.2 and
Python 3.12.10. The Lean interface and axiom checks covered
245 registered theorems and 869 declarations. Nanoda checked
34,818 declarations without error. The B292 exact replay, all
95 Python unit tests and both Go packages passed. The replay
uses public integer arithmetic and introduces no new encrypted
measurements.
[B292 replay and proof scope](../batches/292-repeated-drop.md) ·
[Independent review](batch-292-independent.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `2fccf8bf46cad4c3c18e152ca7ca38b3cb7819761821b1f1c534485819498bcc` |
| `check-independent.sh` | `3073544f5551910f709d5bde8315da66743db392130c0fba6395f248db3810ad` |
