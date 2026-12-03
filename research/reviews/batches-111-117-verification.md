# Verification of Batches 111–117

Local verification ran on 2026-12-03 KST on Apple M1 Max,
macOS 27.2.1 arm64 with Go 1.25.2, Lean 4.29.1, Python 3.12.10,
and NumPy 2.3.5. [Batch decisions](../decisions/batches-111-117.md)

- `tools/verify.sh` passed. It replayed the Lean kernel, audited
  axioms and theorem interfaces, replayed the archived evidence,
  and ran 66 Python tests plus both Go suites. Four statements
  were added and all prior interfaces were preserved.
  [Statement snapshot](../theorem-statements.txt)
- `tools/check-independent.sh` passed with the pinned exporter
  and Nanoda. It checked 32,556 declarations with no errors and
  reported the allowed axioms `propext`, `Quot.sound`, and
  `Classical.choice`.
- The encrypted experiments ran separately on the local CPU.
  The gate replays their retained artifacts. The independent
  review checked the exact counterexamples, artifact arithmetic,
  and the parity contract. The collected timings are diagnostic.
  [Independent review](batches-111-112-independent.md)
