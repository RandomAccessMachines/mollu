# Verification of Batches 101–106

Local verification ran on 2026-12-03 KST on Apple M1 Max, macOS
27.2.1 arm64, with Go 1.25.2, Lean 4.29.1, Python 3.12.10, and
NumPy 2.3.5. The experiment receipts record their individual runtime
environments and reproduction commands. [Batch decisions](../decisions/batches-101-106.md)

- `tools/verify.sh` passed. This ran Lean replay, the axiom audit,
  theorem-interface checks, archived experiment replay checks, 66
  Python tests, and the CKKS and quantized Go suites. Three new
  categorical-rounding statements were registered. All prior
  statements retained their interfaces.
  [Statement snapshot](../theorem-statements.txt)
- `tools/check-independent.sh` passed with the pinned exporter and
  Nanoda. It checked 32,528 declarations and reported only the
  permitted foundational axioms `propext`, `Quot.sound`, and
  `Classical.choice`. The new Lean proofs establish three algebraic
  identities. The common-cut completeness argument, word arithmetic,
  and encrypted implementation have separate evidence.
  [Independent mathematics and execution review](batches-101-102-independent.md)
- The encrypted holdout, packed CKKS gate, and raised-bank experiments
  ran locally during batch development. The standard verification
  gate replays their receipts. The pinned Sage estimates are ordinary-LWE
  proxies with different distribution and transcript assumptions from
  the deployed construction.
  [Holdout](../batches/102-categorical-cubic-holdout.md) ·
  [Packed gate](../batches/105-packed-odd-gap-gate.md) ·
  [Raised bank](../batches/106-raised-cubic-parameters.md) ·
  [Sage inputs and results](../batches/104-cubic-security-screen.md)
