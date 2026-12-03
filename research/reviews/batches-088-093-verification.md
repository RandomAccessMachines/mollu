# Local verification for Batches 088–093

The full `tools/verify.sh` gate passed on Apple M1 Max, macOS
27.2.1 ARM64, Go 1.25.2, Lean 4.29.1, and CPython 3.12.10
with NumPy 2.3.5. The gate replayed the accepted Lean library,
audited the registry, compared theorem interfaces, ran 66 Python
unit tests and both Go suites, and checked the archived research
receipts. The statement snapshot adds the two frozen
`Mollu.MomentCertificate` interfaces. The new proofs depend on
`Classical.choice`, `Quot.sound`, and `propext`.
[Repository gate](../../tools/verify.sh) · [Frozen interfaces](../batches/089-moment-certificate.md)

The pinned `tools/check-independent.sh` also passed. Nanoda checked
32,525 declarations in the proof dependency closure with zero
errors. [Independent checker](../../tools/check-independent.sh)

The local opt-in encrypted runs produced the Batch 088 failed
qualification and the Batch 092 qualification and diagnostic
timing receipts. The gate replays those receipts, including the
frozen failure and absence of a timing reservation. Independent
reviews also checked the exact dual witness and shared extraction,
the charged cache prefix, and the word-ring obstruction. The full
model-dependent finite sweeps use the pinned sibling checkpoint.
[Encrypted qualification and timing review](batch-092-independent.md) · [Polynomial witness](batch-089-independent.md) · [Cache prefix](batch-091-independent.md) · [Word-ring check](batch-093-independent.md)
