# Verification for Batches 279–283

Both `tools/verify.sh` and `tools/check-independent.sh` exited zero
on integrated source
[`6323a82`](https://github.com/RandomAccessMachines/mollu/commit/6323a82a6484104e7d7c8aa44239ee68130d0f81).
The local macOS 27.2.1 ARM64 run used Lean 4.29.1,
Go 1.25.2, Python 3.12.10, and NumPy 2.3.5. It checked
the Lean interface snapshot and axiom audit, the exact and
archived numeric replays, 93 Python unit tests, and both Go
packages. Nanoda checked 34,802 exported declarations without
errors. No Lean statements changed in these batches.

The separate native Go experiments and original failing
attempts are recorded with their actual executable revisions
and commands. The full gate replays their saved data.
These batches contain no new timing campaign.
[Producer and scalar decisions](../decisions/batches-279-283.md)

| Log | SHA-256 |
| --- | --- |
| `verify.sh` | `c8c9cdc69d0cd168620d8f6d4fac00196ba23ae9020f29d46aaa4dfec24631e4` |
| `check-independent.sh` | `22386f61232beb777b99cd976c7bae92e51f42ae67233c9e834117255f288d56` |
