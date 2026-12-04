# Verification for Batches 262 and 263

`tools/verify.sh` and `tools/check-independent.sh` both exited zero
at [source 59df4d6](https://github.com/RandomAccessMachines/mollu/commit/59df4d68f71314733f7339eabdaadb5e3d17620a)
under macOS 27.2.1 ARM64 with Go 1.25.2, Lean 4.29.1, CPython
3.12.10 and NumPy 2.3.5. Lean replay, the theorem-interface and
axiom audits, 91 Python tests, both Go suites and archived campaign
replays passed. Nanoda checked 34,797 declarations without errors.
The ordinary Go suites leave the gated benchmark paths unexecuted.
The B262 and B263 reports separately record actual native correctness
runs and binary-bound archive checks. [B262](../batches/262-native-rounded-mask.md) ·
[B263](../batches/263-sharded-ckks-rms.md)

Gate log SHA-256
`49c89522942032313545f75d03c25d1a1464d9848366ea2910b7ecf39d2de29b`.
Independent log SHA-256
`030fbcf258ddc026111256d7c5514303ac529cbc9f25bb6d93503fa7c90cbcd9`.
