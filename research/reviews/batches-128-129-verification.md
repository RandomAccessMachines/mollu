# Verification of Batches 128–129

The local platform was Apple M1 Max, macOS 27.2.1 arm64,
Go 1.25.2, Lean 4.29.1, Python 3.12.10 and NumPy 2.3.5.
The standalone independent grid replay also used NumPy 2.3.2.

- `tools/verify.sh` passed Lean build and kernel replay,
  the axiom and theorem-interface checks, 67 Python tests
  and both Go suites. Existing theorem statements are intact.
- `tools/check-independent.sh` passed with the pinned exporter
  and Nanoda. It checked 32,768 declarations with zero errors
  and reported `propext`, `Quot.sound` and `Classical.choice`.
- The extended encrypted `TestBatch128DeepValueFold` ran on
  macOS arm64. Both archived acceptance commands passed with
  the actual measured binary hash. The targeted invalid-receipt
  test rejects missing input hashes, a nonfinite timer and a
  final phase inconsistent with the head and mean phases.
- The optional checkpoint-dependent full-grid scans ran at
  shifts 27 and 28. The exact nine-pair sweep and held-out
  witness run in the ordinary gate. The grid receipts describe
  the executed local scans. [Commands](../decisions/batches-128-129.md#reproduction)
- The quantized Go suite cross-compiled to Linux ARM64. The
  fresh B128 encrypted campaign executed on macOS ARM64.
- The preceding B123–127 commit `c4354b9` completed hosted
  verification on Ubuntu 24.04 and macOS 15. The current
  record reports local execution for B128–129.
  [Preceding hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47039944739)
