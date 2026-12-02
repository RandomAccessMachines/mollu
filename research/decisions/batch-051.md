# Batch 051 close the degree-six trial at fresh model fidelity

The calibrated degree-six SiLU polynomial passed both reserve
gates after the complete down projection. Its original-model
error was 0.677% aggregate and 4.166% worst row. The selected
complex step was `ε=1/64`. On four new contexts, the separated
gate's aggregate stayed at 0.777% while its worst row reached
27.000%. The complex-step construction had 0.778% aggregate
and 25.540% worst row. Both missed the same 15% limit. The
failure remains after dropping all eight new positions whose
feature values recur in a previous context.
[Frozen protocol](../batches/051-complex-step-ffn.md) ·
[Captured trace and results](../../benchmarks/batch-051-stories-ffn-transfer.json)

The real and complex-step paths fail on the same held-out
row. The step itself introduces 0.135% aggregate drift
relative to the original block output. Small approximation
error at the bulk of the inputs therefore did not establish
the contract at every output row. Close this fit before
encrypting the pretrained workload. Batch 052 changes the
scalar approximation criterion and uses a new split.
[Interval-controlled follow-up](../batches/052-interval-controlled-ffn.md)

## Exact calculation and alternative encoding

Lean verifies that the imaginary part of each monomial
`(t + i h)^n` receives only the odd binomial terms, with
the explicit alternating sign and combinatorial coefficient.
The linear term gives the derivative and the third and
higher odd powers give the finite-step error. The cubic
example has a nonzero remainder. The CPU model also computes
the difference between the two exact rational block outputs
on every held-out sample. Its Gaussian-integer evaluation
agrees with the independent floating projection within the
checked tolerance. The global rational box bound is loose.
Ciphertext arithmetic error requires the backend checks.
[Lean identity](../../Mollu/ComplexStep.lean) ·
[Exact executable comparison](../../experiments/stories_ffn_integrated.py)

A separate calibration search re-encodes the even polynomial
in the central-factorial basis. At degree `2i`, the basis term
is the sum of two consecutive generalized binomial values.
It is integral at every signed integer gate. Since each
factorial denominator is invertible modulo the selected
batching primes, compilation lowers the basis to the same
monomial support in each lane. Fixed divisors are credited
to both baselines.

The selected fixed-point encodings reduce required centered
capacity from 103 to 96 bits. Exact CRT reconstruction passes
on all 512 input rows with the recorded per-coordinate
centers. At a 50-bit prime cap this is three lanes versus two.
Both already use two lanes at 55 or 60 bits. The two locked
encodings miss fresh model fidelity at 28.94% and 29.86%
worst-row error. This is exact representation evidence
separate from the rejected classifier transfer. It leaves
encrypted noise, cost and usefulness at a passing profile open.
[Exact basis and lane receipt](../../benchmarks/batch-051-stories-ffn-exact-basis.json) ·
[Independent replay](../reviews/batch-051-independent.md) ·
[Integer-valued basis precedent](https://cs.uwaterloo.ca/~smwatt/pub/reprints/2008-casa-symdecomp.pdf)

## Replay

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p .check/b051
python3 -m experiments.stories_ffn_integrated calibrate \
  .check/b050/stories260k-ffn-trace.json > .check/b051/profile.json
python3 -m experiments.capture_stories_ffn --out .check/b051/fresh \
  --prompt-file research/fixtures/stories260k-ffn-051-prompts.json \
  --prompt-sha256 57392865a69390b958073dc58e3ea3373534eb3b2efd155dd319da80e2df8e5c
python3 -m experiments.stories_ffn_integrated evaluate \
  .check/b050/stories260k-ffn-trace.json .check/b051/fresh/stories260k-ffn-trace.json \
  .check/b051/profile.json > .check/b051/transfer-replay.json
python3 -m experiments.stories_ffn_exact_basis \
  .check/b050/stories260k-ffn-trace.json .check/b051/fresh/stories260k-ffn-trace.json \
  .check/b051/profile.json --check benchmarks/batch-051-stories-ffn-exact-basis.json
```

The earlier capture can be regenerated with the Batch 050
command. The comparison explicitly binds the revised profile
to the current capture manifest and preserves the archived
byte identities. [Batch 050 reproduction](batch-050.md#reproduction-and-decision)
