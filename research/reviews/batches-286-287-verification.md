# Verification for Batches 286–287

The complete `tools/verify.sh` and independent
`tools/check-independent.sh` both exited zero from
[`9286b7b`](https://github.com/RandomAccessMachines/mollu/commit/9286b7b3d30667d0cf596bf99d59fb417eb032c8).
The local host ran macOS 27.2.1 ARM64, Lean 4.29.1,
Go 1.25.2, Python 3.12.10, NumPy 2.3.5 and Lattigo v6.2.0.
The Lean interface check preserved all prior statements
and added the new upper-giant bound. The axiom audit passed,
95 Python tests passed, and both Go test packages completed.
Nanoda checked 34,803 exported declarations without errors.
B286 and B287 are exact public replays with no new native
evaluation or timing campaign.
[Directed rounding review](batch-286-independent.md) ·
[Independent scale derivation](batch-287-independent.md)

Ubuntu on both earlier hosted pushes failed a B282 text
diff on one descriptive complex diagnostic. The computed
values differed by about `7.8e-14`. Both companion macOS
jobs were cancelled. The corrected verifier retains the
historical receipt, enforces exact digest and integer
fields, rejects nonfinite values, and applies B282's
existing diagnostic tolerance to descriptive floats.
The frozen `5e-4` rejection decision and raw profile
binding still run. Local regression and independent mutation
checks exercised all of these distinctions.
[Earlier hosted failure](https://github.com/RandomAccessMachines/mollu/actions/runs/47259360443) ·
[Second affected push](https://github.com/RandomAccessMachines/mollu/actions/runs/47260963592) ·
[Structured replay](../../experiments/replay_b282_fresh_scalar.py) ·
[Focused regressions](../../experiments/test_scalar_replay.py)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `ee7fdb973ec4db705709822881b89270eec9865b3d973066e341b8c5ae19f73d` |
| `check-independent.sh` | `7e68f59d4e38ef3c82941ac11ee148651a139ae2de385ac44086958bda499b4d` |
