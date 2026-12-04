# Verification for Batches 293–295

`tools/verify.sh` and `tools/check-independent.sh`
both exited zero on the integrated source
[`7dbfa97`](https://github.com/RandomAccessMachines/mollu/commit/7dbfa97028c4e1a2dfeccf463f63297d57ad2c56).
The local macOS ARM64 run used Lean 4.29.1, Go 1.25.2
and Python 3.12.10. Lean interface and axiom checks
covered 247 registered theorems and 872 declarations.
Nanoda checked 34,834 declarations without errors.
All 95 Python tests, exact replays and both Go packages
passed. The separate targeted Go test reproduced the
bit-identical degree-two Q12 states for the two public
inputs. It used zero masks and no evaluation keys.
[B293 phase review](batch-293-independent.md) ·
[B294 scale review](batch-294-independent.md) ·
[B295 theorem and Go correspondence](../batches/295-power-collision.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `5b63149983922eb8dd2a89e040467220ced615c1dfc20fc80cc2e483cb018e72` |
| `check-independent.sh` | `b1d40bf53b364023e568bac7f41b379542a9f879c9a3c0174d7cb2e2ce5729a7` |
