# Verification for Batches 196–198

On macOS 27.2.1 ARM64 with an M1 Max, Go 1.25.2,
Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5,
both local verification commands exited zero at
`a17437e7d674368dc6bb537ca503edaf36ef1c78`.

| Check | Local result |
| --- | --- |
| Lean build and module replay | Passed, including the two stochastic rounding statements. |
| Registry, theorem interfaces and axiom audit | Passed, with the prior interfaces retained. |
| Pinned Nanoda | 33,728 declarations checked with no errors. |
| Receipt gate | Passed, including the three new exact replays. |
| Python unit suite | 73 tests passed. |
| Go suites | Both CKKS and quantized suites passed. |

The reviewers independently reproduced the clear
experiments. This cycle did not run new encrypted
work or comparative timing. [B196 review](batch-196-independent.md) ·
[B197 review](batch-197-independent.md) ·
[B198 review](batch-198-independent.md)

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner mollu-verify-196-198 \
  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 1024 \
  --wait-seconds 70 -- bash -euc 'tools/verify.sh && tools/check-independent.sh'
```
