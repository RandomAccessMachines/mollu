# Batches 065–066 verification

The full local gate passed on Apple M1 Max, Darwin 27.2.0 ARM64,
with Lean 4.29.1, Go 1.25.2, and Python 3.12.10 with NumPy
2.3.5. It covered Lean build and kernel replay, the axiom and
statement checks, 66 Python unit tests, both new deterministic
replays in the verification script, and both default Go packages.
The snapshot adds three interfaces and preserves the previous ones.
[Verification script](../../tools/verify.sh) · [Statement snapshot](../theorem-statements.txt)

The pinned independent kernel checker passed. It checked 32,485
declarations in the dependency closure of the registered statements.
The three new targets use only `propext`, `Quot.sound` and
`Classical.choice`. The proofs cover the directed interval, the sign
of a short lift, and the finite translation-packing bound under
their stated premises. They do not interpret the Go or NumPy objects.
[Independent checker](../../tools/check-independent.sh) · [Assumptions](../assumptions.json)

Batch 065's opt-in local timing ran from a prepared binary with
bound source, executable and process evidence. It remains diagnostic.
The gate reruns its exact Go conversion and replays the archived
timing. The replay rejects both a mismatched observer identity and
a rehashed artifact with a failed exact output in a focused local
check. Batch 066's full exact and numerical checkpoint replays
passed against the two frozen captures outside the default gate.
Its default self-test checks the small packing witness. Batch 066
has no encrypted timing or security estimate.
[Batch 065 independent review](batch-065-independent.md) · [Batch 066 independent review](batch-066-independent.md)

```sh
export LEAN_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
tools/verify.sh
tools/check-independent.sh
```
