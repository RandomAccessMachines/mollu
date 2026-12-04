# B336–B339 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` both exited
successfully on clean source `e583aaf5d1c86382e89936f681b454b54cb53449`.
The host was Apple M1 Max, macOS 27.2.1 ARM64, with Lean 4.29.1,
Go 1.25.2 and Python 3.12.10. The cooperative verification lease
was `c81753cb-9426-418e-b4bf-826ecaafe299`. The local run included
both pinned external archives, including the complete B336
Optdigits replays via `MOLLU_OPTDIGITS_ARCHIVE`. The archived
Prune replays ran in the integrated gate. The source-bound
checks ran separately against the authorized pinned checkout.

The gate passed 118 Python tests, both Go packages, Lean kernel
replay, the theorem-interface and axiom checks, and independent
Nanoda checking of 34,855 declarations with the existing
foundational axioms. B339 also ran the independent interval replay
and exact signed-lowering check. The compute results are
correctness and replay checks. B337–B339 traffic and key occupancy
remain modeled. [Batch decisions](../decisions/batches-336-339.md)

The Ubuntu jobs for the two preceding changes reached the 20-minute
limit, first after verification and then during it. The publication
revision gives Ubuntu 30 minutes while preserving the gate and
keeping the macOS budget at 45 minutes. Hosted status is specific to
each revision. [Earlier run](https://github.com/RandomAccessMachines/mollu/actions/runs/47313765782) ·
[Later run](https://github.com/RandomAccessMachines/mollu/actions/runs/47317162510)

Local log SHA-256 values under `.check/b336-b339-final/` are
`bc94c427a38ba52fdf3d711126fe8316627941e5108677b48e6a32b8571cff7d`
for `verify.log` and
`e932ebe5b9aada0814d04b43e7a81b77ada44af87b97c685e53d1fec29fc254a`
for `nanoda.log`.
