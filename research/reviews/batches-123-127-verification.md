# Verification of Batches 123–127

Local checks ran on Apple M1 Max, macOS 27.2.1 arm64,
with Go 1.25.2, Lean 4.29.1, Python 3.12.10 and NumPy
2.3.5 on 2026-12-03 KST.

- `tools/verify.sh` passed Lean build and kernel replay,
  the axiom audit, frozen-interface comparison, archived
  replays, 66 Python tests and the CKKS and quantized Go
  suites. The statement snapshot adds only the two declared
  single-phase bundle targets. [Statements](../theorem-statements.txt)
- `tools/check-independent.sh` passed with the pinned
  Lean exporter and Nanoda. Nanoda checked 32,768
  declarations with zero errors and reported `propext`,
  `Quot.sound` and `Classical.choice`.
- The four extended encrypted commands in the decision record
  ran on macOS arm64. Each corrected raw JSON was replayed with
  its measured-executable hash, with output matching the
  corresponding archived replay. B127's archived separate
  acceptance command passed and the bundle acceptance command
  exited 1 on the two final misses. The routine test gate
  replays those data and runs the unconditional split-scale
  regression. [Commands](../decisions/batches-123-127.md#reproduction)
- The quantized Go suite cross-compiled to a statically linked
  Linux ARM64 test binary. The four fresh encrypted runs in
  this record executed on macOS ARM64.
- Independent review checked the table and head-fold reference,
  both signed phase witnesses, key dependencies and serialized
  payload accounting. [Independent review](batches-123-127-independent.md)
