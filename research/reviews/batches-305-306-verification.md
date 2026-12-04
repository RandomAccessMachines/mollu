# B305–306 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` both exited
successfully at `7f4a112a81ea4d47614d545a3b01362f1fd08504`.
The run used Apple M1 Max, macOS 27.2.1 ARM64, Lean v4.29.1,
Go 1.25.2, Lattigo v6.2.0 and Python 3.12.10. The ordinary
verification lease was `d50250d0-83d0-4f22-a5b2-95ebc39aaa2b`.

| Check | Executed outcome |
| --- | --- |
| Lean replay, exact theorem interfaces and axiom audit | Passed, including the instantiated B305 ideal mean obstruction |
| Python exact and bound observation replay | Passed, including the archived B304 refusal, all eight B305 native decisions, and strict B306 timing eligibility |
| Python and Go regression suites | 102 Python tests passed, along with both Go experiment packages |
| Standalone Nanoda | 34,849 declarations checked without errors, with `propext`, `Quot.sound` and `Classical.choice` reported |

The independently reviewed Lean example assumes the ideal CI
mean law and a centered terminal coefficient. It applies the
existing capacity theorem at the exact executed scale, then
uses the finite sum of the real slots to show that at least
one slot exceeds `1/4` error on the repeated input. The native
encoder and Go execution are linked separately by the numerical
receipts. The qualification and timed native runs preceded this
gate. Here the Python code replays the archived results.
[Lean example](../../experiments/ReferenceCIDenseHeadroom.lean) ·
[B305 independent review](batch-305-independent.md) ·
[B306 independent review](batch-306-independent.md)

The local gate log SHA-256 is
`9babc15cbf338b20a5b81ac4ecb645790f0e8f1dd39850bb2484959f4ef241c9`.
The independent check log SHA-256 is
`4c784243e22731c78526ec0c4a076f847ec7c007d62fbbd2bbe135ed74178284`.
Logs are under `.check/b305-306-final/`.
[Commands and toolchain setup](batches-298-301-verification.md)
