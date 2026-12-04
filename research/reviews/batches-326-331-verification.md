# B326–B331 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` both passed
on clean source `8591729204360199c6e662a8f6eb2d147a33bb70`, on
Apple M1 Max macOS 27.2.1 ARM64 with Lean 4.29.1, Go 1.25.2,
Lattigo v6.2.0 and Python 3.12.10. The cooperative verification
lease was `a6fd17e9-77de-45d7-86cc-f1a67e65cc2f`.

| Check | Result |
| --- | --- |
| Exact phase, price and layout replay | All B326–B331 primary archive and independent checks passed. |
| Native B330 | Two fresh local native key draws ran separately on `52c63a2`. Every tested schedule failed its phase contract. The integrated verification audited the archived stage and lane evidence. |
| Fresh diagnostic receipt validation | The checked parser rejected an omitted stage, a changed lowering scale and a rewritten first failure. |
| Lean, theorem interfaces and axiom audit | The accepted library, recorded interfaces and standalone checks replayed with the foundational policy. |
| Python, Go and Nanoda | All 118 Python tests, both Go packages and 34,855 declarations in the accepted Lean library passed their respective checks. |

The local log SHA-256 values under `.check/b326-b331-final/`
are `7fadcff538d972200c7bacc8b9ec060c6f618801b4f9d1a28b0edb2e9f71bfe4`
for `verify.log` and
`8e1afe33ac8f9f3c7d659f0bfa643c99b7e0a66f7f8acf5a9bcc0e1f966d40ac`
for `nanoda.log`. The verification gate contains no fresh timing
campaign. [Native receipt](../../benchmarks/batch-330-native-tensor.json) ·
[Decisions](../decisions/batches-326-331.md)
