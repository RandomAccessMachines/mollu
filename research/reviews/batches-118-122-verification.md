# Verification of Batches 118–122

Local runs used Apple M1 Max, macOS 27.2.1 arm64, Go 1.25.2,
Lean 4.29.1, Python 3.12.10, and NumPy 2.3.5 on 2026-12-03 KST.

- `tools/verify.sh` passed. Lean replayed the kernel, checked
  frozen theorem interfaces, and audited allowed axioms. The
  snapshot adds the three declared extractor statements. The
  gate replayed the archived arithmetic evidence and ran 66
  Python tests and both Go suites.
  [Statement snapshot](../theorem-statements.txt)
- `tools/check-independent.sh` passed with the pinned exporter
  and Nanoda. It checked 32,595 declarations with no errors
  and reported `propext`, `Quot.sound`, and `Classical.choice`.
- `TestBatch118ServerGap`, `TestBatch119GapRowIsolation` and
  `TestBatch120TraceNoisePlacement` ran separately with their
  CPU diagnostics enabled. Each retained raw receipt was
  replayed with its measured executable hash. The archived
  results include the failed arms. The regular Go tests can
  skip the extended encrypted runs, and the repository gate
  replays their raw data. [Commands](../decisions/batches-118-122.md#reproduction)
- The independent reviewer repeated selected arithmetic,
  including the Trace recurrences and strided value screen.
  [Independent review](batches-118-122-independent.md)
- The quantized Go test binary cross-compiled with
  `GOOS=linux GOARCH=arm64 CGO_ENABLED=0`. The encrypted
  campaigns reported here executed on macOS arm64.
