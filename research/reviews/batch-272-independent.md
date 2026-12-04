# Batch 272 independent scalar review

The independent B263 reviewer reconstructed the coefficient chart and inspected the B272 series, derivative, dyadic rounding and propagation bounds. The reviewed scalar checker has SHA-256 `be598577a03069e12a39da19215d236a11ff399cb595b5cfb6329d17145ff957`. The frozen specification has SHA-256 `811b8ed78a444931939ae5fc3c66678a61a883c9f86ff027ef80ba630d7c3792`. The reviewed receipt has SHA-256 `62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955`. [Scalar checker](../../experiments/stories_b272_fused_inverse.py) · [Frozen specification](../batches/272-fused-inverse-spec.md) · [Receipt](../../benchmarks/batch-272-fused-inverse.json)

- The rational Taylor enclosure for the stock base cosine correctly uses `cos(2π(I+a·e−1/4)/8)`. Modulo-eight reduction applies to that target. All 33 sectors still evaluate the unmodified cosine polynomial at their own arguments.
- The arcsine series term ratio is at most `s²`. The geometric tail, directed square root, derivative bounds after the change from Chebyshev to monomial basis, and the `4ε+2ε²` propagation through each double angle support the stated real scalar enclosure.
- An independent 75-digit Decimal calculation recomputed each polynomial at its fit boundary witness and at 30 stock-input points. It recovered the degree-15 boundary error `1.063658299290e-4`, with derivative maxima approximately `19.98209` and `229.0562` below the bounds. The Decimal spots check different arithmetic and selected points. The outward intervals and interpolation remainder establish the continuous result. [Reviewer executable](../../experiments/replay_b272_independent.py)
- B271's actual paid divisor gives the factor `(1−1/q2)²` in the chart. The resulting inverse shift is at most `20/q2` before sampled ingress error. The candidate and its closest cost comparison still need native lift, sparse CtS, scaling, complex error, and residual-join evidence. A lower modeled depth against the ineligible stock degree-seven inverse does not establish an implementation advantage over a tuned qualifying baseline.

```sh
python3.12 -B experiments/replay_b272_independent.py .
```

The independent Decimal spots and the author replay passed locally on Darwin ARM64 under Python 3.12.12. The review scope is the scalar model, its archived coefficient binding and the stated cost comparison.
