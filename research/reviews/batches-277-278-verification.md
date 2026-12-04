# Verification for Batches 277–278

The complete `tools/verify.sh` and pinned `tools/check-independent.sh`
checks ran on integrated B277 source
[`b240a15`](https://github.com/RandomAccessMachines/mollu/commit/b240a15c7bd414ebbc42132d01d9f92d7bfb6992)
and integrated B278 source
[`20fe745`](https://github.com/RandomAccessMachines/mollu/commit/20fe745a9dc7aecef3316a24575b5fb3c6c2d241).
Both runs completed the Lean replay, interface and axiom audit, 93
Python tests and the two Go test packages on macOS 27.2.1 ARM64
with Lean 4.29.1, Go 1.25.2, Python 3.12.10 and NumPy 2.3.5.
The independent checker reported 34,802 declarations checked
without errors on each run. No Lean statements changed in these
two batches. [B277 independent attribution](batch-277-independent.md) ·
[B278 independent scale and CtS replay](batch-278-independent.md)

B277's native scalar probe is opt-in and was executed separately
before the full suite, with a fresh key. The B278 public Go
regression is included in the normal suite. Its separate targeted
invocation also reproduced the entire frozen zero diagonal
inventory. No full encrypted performance window ran. [B277 native diagnostic](../batches/277-compact-scalar.md) ·
[B278 native public encoder](../batches/278-short-scale.md)

| Integrated source | `verify.sh` log SHA-256 | `check-independent.sh` log SHA-256 |
| --- | --- | --- |
| `b240a15` | `ff87fa4f166facc0e93b8b9e48fafecde5114008e2b9368c2f51537643ab59a9` | `115cf3c1a63c3ba36d4b3a75cca0d84023dc37c58f03af6b4e11196679e19b6f` |
| `20fe745` | `0bedf3c3f82b15fc489ee8b0eae3a931716d107d707c3a60884e87120e1228b0` | `115cf3c1a63c3ba36d4b3a75cca0d84023dc37c58f03af6b4e11196679e19b6f` |
