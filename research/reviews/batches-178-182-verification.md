# Verification for Batches 178–182

The local acceptance environment was macOS 27.2.1 ARM64 on an
Apple M1 Max, with Go 1.25.2, Lean 4.29.1, Python 3.12.10 and
NumPy 2.3.5. The direct encrypted B178 and B179 runs use the
source bindings and actual fresh draws in their receipts. The
Prune checks ran on fresh scratch archives of the public pin
`92f74869e20f9c9b07b7cb6cd7938004769234ed`. They reproduce the
B181 logged structural values and both B182 JSON artifacts.
[B178 reproduction](../batches/178-module-sign-return.md#reproduce) ·
[B179 reproduction](../batches/179-early-dot-scale.md#reproduction-and-handoff) ·
[Prune reproduction](../batches/182-prune-session-trace.md#reproduction)

Run the repository gate from the Mollu root with the pinned
Python dependencies and resources available.

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner verify-178-182 --kind verification \
  --cpu 3 --ram-mib 12288 --scratch-mib 512 -- \
  bash -euc 'tools/verify.sh && tools/check-independent.sh'
```

On this host the kernel replay, axiom audit, theorem interface
comparison, numerical and exact data replays, 73 Python tests,
and both Go module suites passed. The three new registered
interfaces were added without changing previous statements.
The pinned `lean4export` and Nanoda check passed on the same
source. Nanoda processed 33,603 declarations. The accepted
proof and executable source is `1c4433d`. Subsequent commits
through the verification record add documentation.
The full Go module command compiles the opt-in B178/B179
drivers. Their separate targeted commands provide actual
encrypted execution evidence. The other main results use the
specified exact models and plaintext replay.
[Independent review](coordinated-batches-178-182.md)

The previous integrated revision `391fdfd` completed hosted
verification on Ubuntu 24.04 and macOS 15. The exact revisions
remain individually identified in Actions. [Previous hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47110533190) ·
[Current workflow](https://github.com/RandomAccessMachines/mollu/actions/workflows/verify.yml)
