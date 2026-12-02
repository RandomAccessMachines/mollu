# Batches 067–068 verification

The local full gate passed on Apple M1 Max, Darwin 27.2.0
ARM64, Go 1.25.2, Lean 4.29.1, Python 3.12.10 and NumPy
2.3.5. It ran the Lean kernel replay and axiom and
interface checks, all 66 Python unit tests, and both Go
suites. The accepted snapshot adds one interface, with
the earlier interfaces preserved.
[Verification script](../../tools/verify.sh)

Pinned nanoda checked 32,503 declarations in the dependency
closure. The added rank theorem uses only the three accepted
foundational axioms. The full checkpoint determinant replay
and additional independent check passed. The Lean theorem
uses column independence as a premise.
[Rank proof](../../Mollu/AffinePackingRank.lean) · [Independent review](batch-068-independent.md)

The small encrypted test checks each B067 layout through the
FFN release. The opt-in pretrained qualification was executed
separately and stopped at one observed output violation.
No large timing phase was started. The raw receipt and command
log carry that distinction.
[B067 review](batch-067-independent.md) · [B067 decision](../decisions/batch-067.md)
