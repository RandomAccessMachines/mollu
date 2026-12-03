# Verification for Batches 223–229

Both `tools/verify.sh` and `tools/check-independent.sh` exited
zero at [0e6c953](https://github.com/RandomAccessMachines/mollu/commit/0e6c9534319e56c23b38f94318898b1edc40d705).
The local run used Apple M1 Max, macOS 27.2.1 ARM64,
Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.
The ordinary coordinated verification allocation used three CPU
slots, 6,500 MiB RAM and `GOMAXPROCS=2`.
[Resource policy](../operations.md#compute-reservations)

The full gate rebuilt the library and replayed the Lean kernel,
audited declarations, checked registered interfaces, ran 81
Python tests and passed both Go module suites. The only snapshot
additions are the two B225 statements. They use the existing
foundational axiom set. The pinned Nanoda replay independently
checked 33,766 declarations with zero errors.
[Frozen statements](../batches/225-early-carry-spec.md) ·
[Theorem interfaces](../theorem-statements.txt)

The fresh native runs are separate from the archive gate.
B223 completed its encrypted remainder and rejected the weighted
output. B225 passed the prepared receiver. B226 preserves the
first metadata defect, a distinct raw guard failure and the
corrected field-193 weighted failure. B227 samples one nonzero
carry and selected result. B228 samples a full head vector and
its same-bank separate-projection control. Each report links the
compiled source, actual raw artifact and fresh-run command.
B224 and B229 ran exact checks without issuing new keys.
[Decisions and run links](../decisions/batches-223-228.md) ·
[B229](../batches/229-packed-selector.md)

Independent reviewers reproduced the arithmetic, including the
complete B229 switch counterexample and B228's conditional
fixed-gain headroom bounds. These CPU experiments used ordinary
correctness allocations. No eligible performance campaign,
local Linux run, uniform precision certificate or joint security
claim was added by this verification.
[B228 review](batch-228-independent.md) · [B229 review](batch-229-independent.md)
