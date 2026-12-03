# Verification of Batches 107–110

Local verification ran on 2026-12-03 KST on Apple M1 Max,
macOS 27.2.1 arm64 with Go 1.25.2, Lean 4.29.1, Python 3.12.10,
and NumPy 2.3.5. [Batch decisions](../decisions/batches-107-110.md)

- `tools/verify.sh` passed. It replayed the Lean kernel, audited
  axioms and theorem interfaces, replayed the archived evidence,
  and ran 66 Python tests plus the CKKS and quantized Go suites.
  The interface snapshot adds the three frozen residue statements.
  All prior statements retain their interfaces.
  [Frozen specification](../batches/108-residue-lean-targets.md) · [Statement snapshot](../theorem-statements.txt)
- `tools/check-independent.sh` passed with the pinned exporter
  and Nanoda. It checked 32,543 declarations and reported only
  the allowed foundational axioms `propext`, `Quot.sound`, and
  `Classical.choice`. The proofs concern modular congruence and
  half-cell correctness under explicit premises. They do not
  measure residual noise or establish a security claim.
- The full ordered-pair model sweep ran against the pinned
  checkpoint, and the stored comparison and witnesses replayed.
  The B108 transport, B109 modular suffix, and B110 stock CKKS
  cut executed on local CPU and were replayed against their
  retained binary and artifact hashes. The standard gate
  reads the archives. These timing windows were diagnostic.
  [Finite independent review](batch-107-independent.md) · [Encrypted artifact review](batches-108-110-independent.md)
