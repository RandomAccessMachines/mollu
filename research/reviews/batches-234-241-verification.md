# Verification for Batches 234–241

`tools/verify.sh` and `tools/check-independent.sh` both
exited zero for the integrated experiment source
[`8f68cf6`](https://github.com/RandomAccessMachines/mollu/commit/8f68cf694f024401ac0b3abce8df3003e2fb16ea).
The CPU host was an Apple M1 Max on macOS 27.2.1 ARM64. The gate
used Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.
The verification included both Go modules, all 85 Python tests,
the exact and native-receipt replays, all registered Lean
interfaces, and the project axiom audit. The existing BatchBoot
archive was available locally and its full B235 byte replay passed.
The pinned independent Nanoda checker processed 33,766 declarations
with zero errors. The theorem statements and foundational axiom
policy are unchanged. [Predecessor verification](batch-233-verification.md)

The local full gate reports archive replays for B234–B241.
Native samples were executed separately and are bound to their own
source, tool versions, receipts and frozen contracts. B236 keeps its
failed BGV and CI profiles. B239 remains ineligible after its three
CI extrema failures. B241 passes the declared timing and numerical
gates in the reserved Prune and Mollu window. [Batch decisions](../decisions/batches-234-241.md)

The subsequent verification and security addendum documents the
separate pinned Sage session and adds an opt-in screen. The source
preserves the quoted raw estimator receipt. Focused checks bound
the measured Q values to the eligible campaign and rejected a stale
identifier and altered basis. No estimator is invoked by the
ordinary repository gate. [Security run and replay boundary](batch-241-lwe-screen.md)

Local verification executed on macOS ARM64. The CPU measurements
also executed on that host. The archived observer distinguishes
the main measurement from the sampled correctness validations.
The log hashes are
`d1346e49bc7f792b3261197bc442074f07622f38c9cc01e3f529984b378a59b0`
for the combined gate and
`5f1e819b921e85722dace3e1b8df523697e825cf08621a80ab59ec6c6488c298`
for the Nanoda log.

```sh
MOLLU_BATCHBOOT_ARCHIVE="$PWD/.check/b037/batchBoot.zip" bash tools/verify.sh
bash tools/check-independent.sh
```

The B235 replay needs the pinned archive from its batch instructions.
In an environment without it the standard gate records that one
optional external-archive replay as skipped and retains the other
checks. [Archive and exact replay](../batches/235-sparse-batch-ingress.md#reproduce)
