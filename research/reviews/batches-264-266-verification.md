# Verification for Batches 264–266

`tools/verify.sh` and `tools/check-independent.sh` exited zero on
[integrated source b9e08a0](https://github.com/RandomAccessMachines/mollu/commit/b9e08a05f3aa593ab69c13dd0f321bc0548f50fb).
The local host used macOS 27.2.1 ARM64, Go 1.25.2, Lean 4.29.1,
CPython 3.12.10 and NumPy 2.3.5. Lean replay, theorem interfaces,
the axiom audit, 93 Python tests, both Go suites, and all added
archived replays passed. Nanoda checked 34,797 declarations
without errors. The Go suites do not rerun opt-in encrypted
campaigns. The native records separately identify their executed
source, correctness draws and eligible timing attempts.
[B264 native](batch-264-independent.md) ·
[B265 eligible](batch-265-independent.md) · [B266 exact](batch-266-independent.md)

The verification and independent log SHA-256 hashes are
`9214f8aa8629fd88c16a1faf2a3d85032e69848bf73373c9e4494bba8d561ba3`
and `899c637cf524c95f808eb0adaf3a4a9a0cd942e67891e1491cab097e2a79d4e8`.
