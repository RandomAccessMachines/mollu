# Verification for Batches 250–252

`tools/verify.sh` and `tools/check-independent.sh` both exited zero
at [integrated source 5abbeb0](https://github.com/RandomAccessMachines/mollu/commit/5abbeb0d8601a494420fa903440beb111dbdb5aa).
The local Apple M1 Max host ran macOS 27.2.1 ARM64, Lean 4.29.1,
Go 1.25.2, CPython 3.12.10 and NumPy 2.3.5. The gate passed 86
Python tests, both Go suites, the axiom audit, the registered
Lean interface snapshot and the archive replays. The B235 replay
used the pinned local BatchBoot archive. Nanoda checked 33,767
declarations with no errors. These batches use the existing
Lean interfaces. [Baseline verification](batches-242-249-verification.md)

The B250 archive and separate subring checker reproduce all
three canonical early-low failures. The B251 replay verifies
the native same-request differential, which executed separately
on macOS ARM64. The B252 oracle checks the exact feature switch
frontier and prior composition against the actual B249 key
manifest. B250 and B252 made no native draws.
[Decisions and reproduction links](../decisions/batches-250-252.md)

The local verification output SHA-256 is
`8b097d6fb5b00a13ebacd33e3bf9e8fa9e891786e010fb2c1ae627186a2e6a11`.
The independent gate output SHA-256 is
`0e68e7cb76ebf08da18b3616e816145ed2d21c381b41c1e6d0a4e450447c26ef`.

```sh
MOLLU_BATCHBOOT_ARCHIVE="$PWD/.check/b037/batchBoot.zip" bash tools/verify.sh
bash tools/check-independent.sh
```
