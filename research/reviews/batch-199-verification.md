# Verification for Batch 199

The corrected native campaign and integrated acceptance ran
on macOS 27.2.1 ARM64 on the M1 Max host. The pinned tools
were Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.

| Local check | Result |
| --- | --- |
| Fresh corrected native diagnostic at `0f6458f` | Passed the planned failure and positive-control checks over two key draws. The first aliased-key receipt is disqualified. |
| Integrated `tools/verify.sh` at `ffa8bc9cc1e73a5bb35a29238ae5ff14fb282da4` | Exited zero. Lean build, replay, axiom and interface audit, exact receipts, 73 Python tests and both Go suites passed. |
| Pinned `tools/check-independent.sh` at the same revision | Exited zero. Nanoda checked 33,728 declarations with no errors. |

Batch 199 adds no Lean statement or cryptographic security
claim. The new Go driver ran again in the local Go suite.
The archived receipt comes from the separately bound
corrected execution. Independent review replayed its
arithmetic and audited the artifacts and code.
[Independent review](batch-199-independent.md) ·
[Native reproduction](../batches/199-low-code-rotation.md) ·
[B196–198 verification](batches-196-198-verification.md)

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner mollu-verify-199 \
  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 1024 \
  --wait-seconds 70 -- bash -euc 'tools/verify.sh && tools/check-independent.sh'
```
