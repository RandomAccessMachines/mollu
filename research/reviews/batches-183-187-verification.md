# Verification for Batches 183–187

The acceptance run used the CPU-only macOS ARM64 host with
Go 1.25.2, Lean 4.29.1, Python 3.12.10 and NumPy 2.3.5.
At integrated source `018e92d`, `tools/verify.sh` passed the
Lean replay, theorem-interface and axiom audits, exact receipt
replays, 73 Python tests and both Go module suites. The pinned
Nanoda run via `tools/check-independent.sh` checked 33,676
declarations with no errors. Later changes in this batch were
documentation.
The new B183 native trace is a paired numerical rejection under
its frozen gate. The raw and replay files preserve that result.
The native worker was run separately from the ordinary Go
module test. B184 through B187 use exact arithmetic and public
data. Independent Verification reconstructed the held-out
inputs, phase and key-count witnesses, and real residue
intervals. [Native reproduction](../batches/183-b179-holdout.md) ·
[Independent review](coordinated-batches-183-187.md)

Use the repository's pinned environment and cooperative CPU
allocator for the full acceptance command.

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner verify-183-187 --kind verification \
  --cpu 3 --ram-mib 12288 --scratch-mib 512 -- \
  bash -euc 'tools/verify.sh && tools/check-independent.sh'
```

The earlier `1d27119` integrated revision passed hosted
verification on Ubuntu 24.04 and macOS 15. Check exact commit
identity before transferring a CI claim to later work.
[Previous hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47121563976) ·
[Current workflow](https://github.com/RandomAccessMachines/mollu/actions/workflows/verify.yml)
