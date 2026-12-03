# Verification for Batches 191–195

Local acceptance ran on macOS 27.2.1 ARM64 on the M1 Max,
with Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.
The source was `d9fdc3b` with the registry and replay hooks in
the integration commit. Both verification commands exited zero.

| Check | Result |
| --- | --- |
| Lean build, module replay, interface check and axiom audit | Passed. No Lean statements or interfaces changed in this cycle. |
| Exact and archived receipts | Passed, including the B191 native-receipt binding, B192 gain, B193 embedded dual and B194–195 replays. |
| Python unit suite | 73 tests passed. |
| Go suites | Both CKKS and quantized suites passed locally. |
| Pinned Nanoda | Independently checked 33,719 declarations with no errors. |
| Fresh encrypted evaluation | The separate B191 sparse diagnostic passed at Q1 and reproduced the predicted Q0 failure location. |

The default gate replays B191's receipt and compiles its Go test.
Fresh keys and native evaluation require the command in the batch.
B193's full checkpoint binding was checked independently. The
default gate verifies the embedded exact proof without downloading
that checkpoint or running the original solver. The B194 and B195
receipts check clear arithmetic. No campaign contributed eligible
comparative timing. [B191 reproduction](../batches/191-wide-field-bit.md#reproduction) ·
[Independent B191–193 review](batches-191-193-independent.md) ·
[Independent B194–195 review](batches-194-195-independent.md)

With the pinned Python first on PATH, reproduce the local gate
under the shared CPU allocator.

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner mollu-verify-191-195 \
  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 1024 \
  --wait-seconds 70 -- bash -euc 'tools/verify.sh && tools/check-independent.sh'
```

The preceding revision `ba95672` passed hosted Ubuntu 24.04
and macOS 15. [Hosted run on `ba95672`](https://github.com/RandomAccessMachines/mollu/actions/runs/47137387708)
