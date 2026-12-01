# Batch 010. Frozen grouped-switch measurement protocol

Frozen on 2026-12-02 KST before the new measurements. The baseline is
`d9269d67f6cf5e9aab750b5476efd314dc5efcd9` on clean `origin/main`. All three
two-35 pairs in the previous raw report ran contiguous first. The old index
formula produces the same order on every even/odd pair with two candidates.

## Primary comparison

Compare contiguous greedy and nonadjacent two-35 layouts at the same
`N=32768`, Q chain, P basis, fixed-weight ternary source and target of weight
16384, truncated discrete Gaussian and common complete union row bank. Use the
exact-division keep-Q kernel on both paths. The target is the same 32 complex
slots at the input level and scale `2^31`. This is an isolated switch.

Run four separately sampled key sets with six separately encrypted fixture
draws per key set. Each draw supplies both candidates. Use the public master
seed `2026120210`, with separate deterministic streams for ordering, source
and target secrets, bank masks and errors, and each input mask and error.
Labels and order are recorded with every trial. The six draws cycle over the
five published signal shapes. For each adjacent trial pair use a seeded
permutation and its reverse. Enumerate both positions equally for each
two-candidate comparison. Give each path one dedicated warmup after validation
and time each path once per trial. Report 24 paired samples and four seed
blocks, with medians, pair-difference and ratio quartiles, and block medians.
Use `GOMAXPROCS=2`. Reserve the machine, and time the evaluation kernel
alone. Setup and validation are untimed.

Reject either path if any ciphertext metadata changes, exact-division
reference comparison disagrees, phase residual disagrees across limbs,
coefficient error exceeds the deterministic per-sample bound, or any complex
output is nonfinite or exceeds absolute slot tolerance `2e-4` (incremental
tolerance against the decrypted input `4e-4`). Stop timing a
key block that fails preflight and mark the run failed. Report maximum absolute
and RMS complex error, maximum relative error over slots with target magnitude at
least `0.05`, and incremental error against the decrypted input. There is no
uniform precision certificate. Stop at the predefined sample count with no
latency-based exclusions or extension.

## Separate exploratory transform ablation

For each of two-42 and two-37, run two key sets of four paired inputs using the
same seed derivation, order and checks. Compare exact division and division-free
lifting under identical reused transforms. Instrument one correctness evaluation
per case outside the timer for inverse/forward Q/P limb calls. Keep static
counts alongside observed calls and exact ring sizes. Compare transform
schedules separately from layout. Native Lattigo with one 56-bit P prime
belongs to the deployment comparison.

Per kernel, report active payload, shared payload and row serialization,
scratch coefficient bytes and timed cumulative allocations. Report process
peak RSS for the entire campaign. The campaign shares its full row union and
cannot attribute resident key reductions or RSS to an individual candidate.

## Environment

CPU host MacBookPro18,2, Apple M1 Max, 10 cores, 64 GiB, macOS 27.2.1
(26B131), Darwin ARM64. Go 1.25.2 and Lattigo v6.2.0. Lean 4.29.1
(`f72c35`), Lake 5.0.0, Python 3.12.10, Rust 1.99.1. The baseline hosted run
46715346391 failed during macOS Lean installation with HTTP 618 and cancelled
the Linux job. Verification results for this batch are recorded separately.
