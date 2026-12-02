# Batches 060–064 verification

On 2026-12-03 KST, the local gate passed on Apple M1 Max,
Darwin 27.2.0 ARM64, Go 1.25.2, Lean 4.29.1 and Python
3.12.10 with NumPy 2.3.5. The result covers Lean build and
kernel replay, the registered statement snapshot, the axiom
audit, the Python replays and all 66 unit tests, and the
default Go suites for `ckks` and `quantized`. The four new
theorem targets use only the three allowed foundational
axioms. All previous registered interfaces were preserved.
[Verification script](../../tools/verify.sh) · [Statement snapshot](../theorem-statements.txt)

The pinned independent exporter and nanoda checker passed,
validating 32,476 declarations in the registered proof
closure. This includes dependencies. The proof records
cover conditional arithmetic and do not certify Go execution,
precision on untested inputs, or cross-scheme security.
[Independent kernel command](../../tools/check-independent.sh) · [Assumptions](../assumptions.json)

The Batch 060 encrypted pilot and Batch 061 encrypted
qualification and timed cohort ran separately on the pinned
model fixtures. Their evidence is source- and fixture-bound.
The default gate replays the recorded arithmetic and timing
artifacts rather than rerunning those opt-in experiments.
Batch 062's retained coefficients also passed the locked
scorer on the original held-out capture. Batch 064's public
boundary and seeded exact comparison ran in the default Go
gate. The CI timing in Batch 061 remains diagnostic.
[Batch 060 review](batch-060-independent.md) · [Batch 061 review](batch-061-independent.md) · [Batch 062 review](batch-062-independent.md) · [Batch 063 review](batch-063-independent.md) · [Batch 064 review](batch-064-independent.md)

```sh
export LEAN_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
tools/verify.sh
tools/check-independent.sh
```
