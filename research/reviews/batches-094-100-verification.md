# Local verification for Batches 094–100

The complete `tools/verify.sh` gate passed on Apple M1 Max,
macOS 27.2.1 ARM64, Go 1.25.2, Lean 4.29.1, and CPython
3.12.10 with NumPy 2.3.5. It replayed the accepted Lean
library, preserved all registered theorem interfaces, checked the
axiom inventory and research registry, and ran 66 Python tests
and both Go suites. The new checks verify the integer table,
source-bound receipts, paired cohort boundaries and exact
witness arithmetic. The all-pair checkpoint-dependent B099 and
B100 projection scans also ran locally.
[Verification gate](../../tools/verify.sh) · [Independent model replay](batches-099-100-independent.md)

The pinned `tools/check-independent.sh` also passed. Nanoda checked
32,525 declarations in the proof dependency closure with zero
errors. [Independent checker](../../tools/check-independent.sh)

The local opt-in encrypted runs produced the 324 B094 and 432
B097 observations, followed by 432 more in B100. The B097 and
B100 executions used the same compiled binary, with separate
fresh key draws. The archived timing remains diagnostic. The
hosted gate replays the stored experiment receipts and exercises
the small regression tests.
[B094 review](batch-094-independent.md) · [B097 review](batch-097-independent.md) · [B100 review](batches-099-100-independent.md)

GitHub's earlier macOS job on `1dfb36a` was cancelled at the
twenty-minute limit during its verification step. Ubuntu
passed on that revision. The macOS allowance is now thirty
minutes and the Ubuntu allowance stays at twenty minutes.
[Prior run](https://github.com/RandomAccessMachines/mollu/actions/runs/47011445588) · [Workflow](../../.github/workflows/verify.yml)
