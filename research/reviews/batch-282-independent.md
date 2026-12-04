# Batch 282 · Independent native scalar review

The original attempt at `ee8786f` logged a fresh-path error
of `4.764137490370038e20`, then failed JSON serialization on
an infinite numerical diagnostic. Its raw output is empty.
The diff to `f3581829ae7e1b1ae35c8f8b6e2fbe1c3dbebbea`
changes only the report for an oversized clear F40 diagnostic.
The accuracy gate and both evaluator calls are preserved.
The complete retry uses a fresh key draw. Its raw SHA-256 is
`6ca5cb4044d2e6a7a83107d5348d029f4aced11b52855b5fdab7b053959e9d57`.
[Original attempt](../../benchmarks/batch-282-first-receipt-failure.log)
· [Retry receipt](../../benchmarks/batch-282-fresh-scalar-raw.json)

The twenty encoded requests match the fixed real roster
`(I+a′e)/18` with the exact B281 chart amplitude. The public
reference subtracts `1/72` for the stock cosine shift and
uses the exact truncated coefficient source and three
double angles. An independent clear evaluation reproduced
the nominal inverse error `7.5584e-5`. Applying the same
clear computation to the decoded input gives `0.0691997`
error for the fresh path and `0.00713615` for the plaintext
body. Both already exceed the frozen gate in clear arithmetic
on those input coordinates.

Both retry paths reach Q5 after the cosine and angles and
Q1 after the inverse. At both boundaries the reported scale
is exactly `2^20`. The recorded native words are finite.
The fresh native inverse error is `5.4594e20`. Evaluating the
clear inverse on its already divergent sine leaves binary64
range for all twenty points. The serialized hexadecimal
diagnostic tracks that overflow separately from the finite
native output.

The transparent control copies the same encoded plaintext
and metadata into a fresh ciphertext body. Its allocated
mask remains zero. This removes fresh input encryption noise.
Its sine arithmetic error against the clear map on the same
decoded input is `1.97206`, and its terminal error to the
target is `11,388.63`. The recurrence models a very small
`T16` power scale of approximately `0.07645` on this basis.
The saved stage boundaries are too coarse to identify the
first internal operation responsible for the discrepancy.
[Native source](../../experiments/quantized/stories_b282_fresh_scalar_test.go)

This rejects the frozen F20 scalar configuration. It leaves
alternative scale schedules, encrypted CtS and a complete
refresh open. The archived Python replay reproduced its
summary byte for byte. The review used the saved data and
pinned source without new ciphertext execution.

```sh
set -o pipefail
python3.12 -B -m experiments.replay_b282_fresh_scalar \
  | diff -u benchmarks/batch-282-fresh-scalar-replay.json -
```
