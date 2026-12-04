# B340–B343 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` both passed
on clean source `cb220d2fe0d561c32e28590ff763199ef82928a6`.
The host was Apple M1 Max macOS 27.2.1 ARM64 with Lean 4.29.1,
Go 1.25.2, Lattigo 6.2.0 and Python 3.12.10. The cooperative
lease was `6afd3ec0-d717-4480-a267-38cf277c4501`. Both external
archives were available for the optional local replays, including
the B341 complete fixed-split numerical experiment.

| Scope | Actual checks |
| --- | --- |
| B340 and B343 | Both primary exact receipt replays and independent paging, staging and lowering checks passed. B340's source-bound check also executed separately with the pinned authorized checkout. |
| B341 | The primary and independent full-system fits ran against the original Optdigits archive and reproduced all held decisions. |
| B342 | The complete Go differential passed. Lean independently checked `B342Slab.auxiliary_address` under `propext` and `Quot.sound`. The pinned Prune CPU whole-prefix control passed on macOS from the local archive. |
| Integrated library | 118 Python tests, both Go packages, Lean theorem interfaces and axiom audit, and Nanoda checking of 34,855 declarations passed. |
| Local Linux | Both default Go suites were built as Linux ARM64 test executables and run in a local Ubuntu 24.04 ARM64 container. B342's focused check ran there separately. |

The local Linux run used the existing image
`sha256:f3ff6f5009cb3b8de09d949f24109461606f626fae231a81f66ba3226c8302a6`
and lease `0bfd28ec-07bf-49a3-a4e2-b379b537e1cd`. The exact
CKKS and quantized test executable SHA-256 values are
`2f200c3d1f7d5d2f169b6e5c18e06ace4542f121fa780f04ac81348edf37b249`
and `3d45b9c0678dc94e715c4e7d5f58f8a24107eb2a039a515a892a92f945e53f06`.
The Lean and Nanoda checks above ran on macOS. Hosted status is
separate. There was no new performance campaign in this gate.

Local macOS log SHA-256 values under `.check/b340-b343-final/`
are `12610cfb2d3e6653958b06a319ee22fab49b71a9a0894367198b5f6bb570e0a9`
for `verify.log` and
`e932ebe5b9aada0814d04b43e7a81b77ada44af87b97c685e53d1fec29fc254a`
for `nanoda.log`. [Research decisions](../decisions/batches-340-343.md)
