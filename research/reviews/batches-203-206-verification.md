# Verification for Batches 203–206

Both repository gates exited zero at `9f352cf` on macOS 27.2.1
ARM64 on the M1 Max. The environment used Go 1.25.2, Lean 4.29.1,
CPython 3.12.10 and NumPy 2.3.5. [Tested source](https://github.com/RandomAccessMachines/mollu/commit/9f352cf)

| Check | Result |
| --- | --- |
| Lean build, module replay, axiom audit and interface snapshot | Passed. The previous interfaces are unchanged. The new carry statement assumes the declared integer representatives and unit tag. |
| Evidence replays | Passed for the B203 native archive, B204 exact witness, B205 rational bound and B206 bound campaign archive. The B206 replay reproduced the interference disqualification. |
| Python and Go | 77 Python tests passed. Both CKKS and quantized Go suites passed. |
| Pinned Nanoda | Independently checked 33,730 declarations with no errors. |

Fresh native executions were separate from the default gate. B203
ran one untimed correctness draw. B206 ran four fresh paired draws
with the reserved observer. Each draw passed the numerical contract
and reproduced the serialized byte accounting. The observer recorded
competing work, making the performance data diagnostic.
[B203 independent review](batch-203-independent.md) ·
[B204 independent review](batch-204-independent.md) ·
[B205 independent review](batch-205-independent.md) ·
[B206 independent review](batch-206-independent.md)

With the pinned Python environment on `PATH`, reproduce the gate
under the CPU allocator.

```sh
export LEAN_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 tools/research_resources.py run --owner mollu-verify-203-206 \
  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 1024 \
  --wait-seconds 70 -- bash -euc 'tools/verify.sh && tools/check-independent.sh'
```
