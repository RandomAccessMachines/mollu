# Batch 064 exact carry passes the pinned conversion boundaries

The guarded carry matched exact centered CRT on all 8,208
public test vectors. The pinned binary64 implementation agreed
on 8,192 seeded random vectors and differed on seven of the
16 deliberately selected midpoint vectors. At `x=(Q−1)/2`,
the shifted representative is `Q−1`. Its exact normalized
carry is one, but the binary64 sum rounds to two. The pinned
target limb differs from the exact result by `−Q mod P`.
The integer guard uses its exact fallback on 15 boundary
vectors and on none of the seeded random vectors.
[Frozen specification](../batches/064-reciprocal-crt-carry.md) · [Raw observations](../../benchmarks/batch-064-reciprocal-crt-m1max.json) · [Independent review](../reviews/batch-064-independent.md)

Two Lean theorems prove a directed per-limb error of less
than two fixed-point units and the guarded floor decision.
Their application assumes the stated multiplication and
division inequalities. The Go fixture compares the full
centered residue against an independent mixed-radix integer
reference. It leaves finite-word refinement and correctness of
other native conversion routines open. The seeded input
distribution exercises the implementation. It supplies no
failure-rate estimate for ciphertext traffic.
[Lean bounds](../../Mollu/ReciprocalCRT.lean) · [Executable fixture](../../experiments/quantized/reciprocal_crt_test.go)

The prototype proves no latency or AI-model gain. Its fallback
uses arbitrary-precision arithmetic and the target-prime
products still use word division. The next kernel experiment
will isolate the carry in an otherwise identical modular
reduction loop. Compare against the pinned float path and
an exact fixed-work control on ordinary and midpoint-heavy
inputs. Count the cost of fallback and check every output.
Retain the best known CKKS FFN as the model cost control
until the kernel is shown to help an admitted workload.
[FFN comparison](../batches/061-real-ci-timing.md)

On the recorded Apple M1 Max, Go 1.25.2 with Lattigo v6.2.0
produced the local receipt below. The test always requires
guarded/exact agreement. The archived stock disagreements
are measured observations on that platform.

```sh
mkdir -p .check/b064
receipt="$PWD/.check/b064/reciprocal-local.json"
(cd experiments/quantized && GOMAXPROCS=2 MOLLU_RECIPROCAL_CRT_RECEIPT="$receipt" \
  go test -p=1 -mod=readonly -count=1 -v -run '^TestBatch064ReciprocalCRTBoundary$')
```
