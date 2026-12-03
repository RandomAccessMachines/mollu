# Verification for Batches 253–256

Both `tools/verify.sh` and `tools/check-independent.sh` exited zero
at [integrated source fc45f21](https://github.com/RandomAccessMachines/mollu/commit/fc45f219c59b4325e91889be8457f7892903c542).
The local Apple M1 Max ran macOS 27.2.1 ARM64, Lean 4.29.1,
Go 1.25.2, CPython 3.12.10 and NumPy 2.3.5. The repository gate
passed the axiom and theorem-interface audits, 91 Python tests,
both Go suites and the archived numerical and provenance replays.
The B235 check used the pinned local BatchBoot archive. Nanoda
independently checked 33,772 declarations without errors.

The first combined attempt at `7f1704e` found package-relative
imports in the new B253 tests during top-level discovery.
The import fixes in `48ded88` and `29591d7` preserve the measured
Go sources, the prepared B256 binary and the original receipts.
The final gate ran the tests through repository discovery.

The B253 and B256 eligible timing runs were separate native
executions with distinct source and observation bundles. The B254
and B255 accuracy campaigns also executed locally at their recorded
sources. The repository gate replays those archived results and
executes its standard Go suites. It does not rerun their timed
campaigns. B254 adds the finite rotation-support theorem and the
concrete instance. The registered interfaces from earlier batches
retain their definitions. [B253 timing](../batches/253-cold-first-transaction.md) ·
[B254 proof and accuracy](../batches/254-native-four-key-fold.md) ·
[B255 differential](../batches/255-sparse-outer-rlwe.md) ·
[B256 timing](../batches/256-outer-rlwe-cold.md)

The local gate output SHA-256 is
`360abbfe2f6d6646fe74eeb244c513274f7e2a764930b666de1289953113042b`.
The independent gate output SHA-256 is
`bfd9d8feb37bf8bd2ad20e725905835d91463255e2d53b0de020237e0c657378`.

```sh
MOLLU_BATCHBOOT_ARCHIVE="$PWD/.check/b037/batchBoot.zip" bash tools/verify.sh
bash tools/check-independent.sh
```
