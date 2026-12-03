# Verification for Batches 200–202

Both repository verification commands exited zero on macOS 27.2.1
ARM64 on the M1 Max. The tested source was `b2db6e4` with Go 1.25.2,
Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.

| Check | Result |
| --- | --- |
| Lean build, module replay, interface check and axiom audit | Passed, including the centered-capacity theorem. Prior theorem interfaces were preserved. |
| Exact and archived evidence replays | Passed, including B200 receipt binding, B201 table inequalities and the portable B202 witness. |
| Python unit suite | 73 tests passed. |
| Go suites | The CKKS and quantized suites both passed. |
| Pinned Nanoda | Independently checked 33,729 declarations with no errors. |

B200's separate encrypted diagnostic used fresh keys. The default
verification replays its archived receipt and compiles the driver.
B202's full checkpoint screen also ran separately. The portable
test verifies the frozen mathematical witness without downloading
the checkpoint. These batches contain no eligible comparative
timing. [B200](../batches/200-high-code-return.md) ·
[B201–202 independent review](batches-201-202-independent.md)

With the pinned Python first on `PATH`, run the repository gates
under the shared CPU allocator.

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner mollu-verify-200-202 \
  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 1024 \
  --wait-seconds 70 -- bash -euc 'tools/verify.sh && tools/check-independent.sh'
```

At the preceding B199 head `3b25f4b`, hosted Ubuntu 24.04 passed.
The hosted macOS 15 job was cancelled before executing any steps
after the service failed to assign a runner. [Hosted B199 run](https://github.com/RandomAccessMachines/mollu/actions/runs/47151819240)
