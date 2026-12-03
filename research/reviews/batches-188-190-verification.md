# Verification for Batches 188–190

Local acceptance used macOS 27.2.1 ARM64 on the M1 Max host,
Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.
Batch 189 used an ordinary shared CPU lease for a single
paired encrypted qualification. It recorded an intentional
negative decision, with the controls passing, and produced
no eligible timing measurements. B188 and B190 exercised
exact coefficient and numerical models. Independent review
replayed the negative native evidence and reconstructed the
arithmetic and guard witnesses separately.
[B188/B189 review](batches-188-189-independent.md) ·
[B190 review](batch-190-independent.md)

The local gate on integrated source `56d430d` passed the
Lean build and replay, registry and theorem-interface
checks, axiom audit, exact receipt replays, 73 Python tests,
and both Go suites. The pinned independent checker replayed
33,719 declarations with no errors. These checks were
actually executed on the local macOS ARM64 host. The
later record changes were documentation. The permanent
gate replays the archived B189 campaign and compiles its
Go test. Fresh draws require the separate command in the
batch.
[Native reproduction](../batches/189-mixed-fold.md#reproduction) ·
[B190 exact reproduction](../batches/190-affine-address.md)

The theorem snapshot adds the two AddressCharacter statements
without changing previous interfaces. The Lean scope is the
integer high-word quotient and the shifted scalar polynomial
root count. The B190 signed word and field return are a
separate implementation correspondence obligation.

With the pinned Python first on PATH, run the full local gate
and pinned independent checker under the ordinary CPU lease.

~~~sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner mollu-verify-190 +  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 512 +  --wait-seconds 70 -- bash -euc 'tools/verify.sh && tools/check-independent.sh'
~~~

The previous pushed revision `08cc8cf` passed both hosted
Ubuntu 24.04 and macOS 15 jobs. These records apply to that
revision. [Previous hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47130339098)
