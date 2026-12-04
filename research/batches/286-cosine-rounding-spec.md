# Batch 286 · Transparent cosine rounding attribution

Freeze 2026-12-04 KST from B284 `a553da1` before replaying any
rounding hypothesis. Use the selected B284 basis and the unmodified
degree-28 cosine from the B268 export. Use the actual candidate
zero-mask B285 stages, 20 archived coordinates, and source `f125330`.
The B285 raw SHA-256 is
`7585ed7937a4a117931890d70ac6260b005f7aa02f95c2522c812262bcf10ff4`.
The B282 public input receipt SHA-256 is
`6ca5cb4044d2e6a7a83107d5348d029f4aced11b52855b5fdab7b053959e9d57`.

First test scalar coefficient quantization by itself. Factor the
Chebyshev polynomial into the four stock degree-28 baby steps and
check exact reconstruction. Compute each positive-degree integer
multiplier by signed nearest rounding of `c·M/S`, where `M` is the
baby accumulator scale and `S` is the input power scale. For its
constant use signed nearest rounding of `c·M`. Certify the integers
against adjacent dyadic bounds on the exact eighth-root cosine scale.
Keep the actual shift and available archived Chebyshev powers fixed
in the comparison. For the unarchived T6, use the stock recurrence
on the actual shifted input and observed T2. Also evaluate the same
model with exact scalar coefficients. Report per-baby coefficient
contributions and the maximum complex discrepancy to the archived
cosine. Accept coefficient rounding alone as an explanation only if
that discrepancy is at most `1e-4` and shrinks by at least `90%`
against the exact-coefficient replay with the same powers.

Independently check the public transparent phase in the degree-64
subring for 32 slots. Recover the initial 64 coefficients from the
pinned 20 public inputs with the same selected roots and 12 trailing
zeros. Check the archive agreement at input, shift and T2, T4, T8,
T16 before using the model for attribution. Evaluate the same four
baby steps with integer coefficients, the three giant joins with
their actual coefficient rescale primes and final Q9 drop. Compute
each rounding residual in local decoded units, and propagate it
through that join's remaining exact powers. Reconcile the sum of
coefficient and rescale residuals with the modeled output. A complete
transparent model match requires at most `1e-8` maximum complex error
at every archived checkpoint through the cosine. Use integers or
directed intervals for model decisions. Label any remaining binary64
slot readouts as descriptive and retain failures or unexplained terms.

Run on public data only. Issue no keys and fit no coefficients. The
result tests stage attribution in this one transparent profile.
Refinement of the Go backend, native encryption noise and a repaired
algorithm require separate evidence.

[Pinned scalar codec](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/scaling.go#L10-L43)
· [Stock baby steps and giant joins](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L165-L245)
· [Stock basis factorization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/utils/bignum/polynomial.go#L258-L321)
