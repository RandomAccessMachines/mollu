# Batch 024 degree 32 meets the fixed-wrap scalar budget

The public domain stayed at all 33 wraps with the Batch 021 radius,
ratio 256, `K=16`, and three double angles. The exact replay subtracts
the enclosed sine truncation term from a grid witness to lower-bound
error against the fractional coordinate. It uses the outward
interpolation bound for the upper endpoint. [Frozen experiment](../batches/024-evalmod-degree.md)

| CosDiscrete degree | Scalar error lower bound | Scalar error upper bound | EvalMod levels | Raised Q primes |
| --- | ---: | ---: | ---: | ---: |
| 30 | 1.50661e-3 | 1.509790772e-3 | 8 | 19 |
| 32 | 3.28033e-5 | 3.5980620e-5 | 9 | 20 |

Degree 30 fails the `2e-4` scalar screen. Degree 32 passes
with one added 60-bit prime `1152921504606601217`. Both retain output
level 3 and scale `2^40`. The table rounds the lower bounds down.
The independent review reproduced the enclosure and used exact
rational evaluation of both outer-wrap witnesses. [Exact comparison](../../benchmarks/batch-024-evalmod-degree-comparison.json)

All three encrypted degree-32 fixtures passed their stage and slot
checks in a fresh Lattigo v6.2.0 Go 1.25.2 macOS ARM64 run. Maximum
complex errors were `1.265e-5`, `7.937e-5`, and `1.729e-6`, close to the
corresponding archived degree-30 values. These are unpaired key draws.
Retain degree 32 as a scalar precision reference at additional depth.
Uniform complex precision, failure probability, and security-normalized
runtime remain open. [Realized degree-32 profile and samples](../../benchmarks/batch-024-evalmod-degree32-darwin-arm64.json)

```sh
mkdir -p .check/b024-reproduce
(cd experiments/ckks && GOMAXPROCS=2 \
  MOLLU_EVALMOD_DEGREE_RECEIPT="$PWD/../../.check/b024-reproduce/degree32.json" \
  go test -count=1 -run '^TestEvalModDegree32Export$' -v)
python3 -m experiments.evalmod_degree | diff - benchmarks/batch-024-evalmod-degree-comparison.json
```

The fresh run records a new key draw. The Python command independently
replays the committed ARM64 profiles. The next cross-scheme experiment
compares packed exact-integer arithmetic with CKKS on the same
quantized attention operations. Treat the degree-32 result as a
precision option for the CKKS reference when its wider wrap contract is
needed. [Agenda](../agenda.md)
