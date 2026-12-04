# B298–301 · Integrated verification

Local `tools/verify.sh` and `tools/check-independent.sh` passed
at `52d62486dad8af849f25fe41b78a2cc7a0d55cd8`. The run used
macOS 27.2.1 ARM64, Lean v4.29.1, Go 1.25.2 and Python 3.12.10.
Both tools ran outside an experimental timing window in the
cooperative verification lease `99a5da12-9f64-4ab6-b991-92de06868ab2`.

| Check | Executed outcome |
| --- | --- |
| Lean replay, axiom audit and registered interfaces | Passed, with 249 registered theorems and 886 audited theorem declarations |
| Python replays and regression suite | Passed, including B298–301 exact checks and 95 unit tests |
| Go package tests | Both `experiments/ckks` and `experiments/quantized` passed |
| Standalone Nanoda | 34,849 declarations checked without errors, with only `propext`, `Quot.sound` and `Classical.choice` reported |

Local log SHA-256 values are
`b62b31518f55bc8e4f63e467506d5dee0fbddb666f27c9a9d4675a54fa1b0fa4`
for the full gate and
`2bdf6c6664bb9a7cf3dc574d281f1630a89edf3dca51d6cbf05b411393d6fa8f`
for the independent check. The raw local logs remain under
`.check/b298-301-final/`.

```sh
export PATH="$PWD/.check/b023/python/bin:$PATH"
export MOLLU_BATCHBOOT_ARCHIVE="$PWD/.check/b037/batchBoot.zip"
export GOMAXPROCS=2 LEAN_NUM_THREADS=2 OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
bash tools/verify.sh
bash tools/check-independent.sh
```

The focused evidence and its independent mathematical checks are
recorded in the [B298 review](batch-298-independent.md),
[B299 review](batch-299-independent.md),
[B300 review](batch-300-independent.md) and
[B301 review](batch-301-independent.md). B301 is a transparent
exact run, with fresh native qualification tracked separately.

The preceding hosted run at `52ad30d8b575d02421aa472984b9453c0ca385b8`
passed on Ubuntu. The macOS job reached the end of the Python tests
and was cancelled at the 30-minute job limit. The workflow now gives
macOS 45 minutes to run the same verification gate. The new hosted
status is tracked separately from this local result.
[Preceding hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47273188049)
