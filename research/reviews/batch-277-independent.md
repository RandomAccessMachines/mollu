# Batch 277 · Independent scale-guard review

The [raw execution](../../benchmarks/batch-277-compact-scalar.json)
at compiled source `8c1a55ba3c512a526ea4d96ca1d3a96574b86fee`
has SHA-256 `e7ef9b17f627742d6711e86252836da4222a2cdb905849991abde63fbb253a41`.
All twenty requested inputs agree with the rounded exact
`(I+a·e)/18` on the frozen grid. The stock wrapper requests the
offset `−1/72`, giving the ideal argument `(I+a·e−1/4)/18`.
The coefficient arrays came from the pinned B268 and B272
receipts. The recorded call exits in the cosine baby step, before
any double angle or F40 inverse. The artifact contains no sine
or final output. [Frozen protocol](../batches/277-compact-scalar-spec.md)
· [Stock normalization and evaluation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L48-L100)

## Exact first rejection

The degree-63 recursion starts with a base-eight split. Its
leading descendants retain `MaxDeg=63`, so the leading
degree-seven and degree-three blocks split again at four and
two. The first two babies are constant-only. Baby `[2]` is the
remainder at four after the leading quotients at 32, 16 and 8.
It lives at Q12 and uses a nonzero (T_2) coefficient equal to
`8(c58−c62)`, approximately `−5.29515e-29`. It compares these
two scales, where `F=2^23` and `T` is the wrapper's target scale
before the double angles.

```text
T^8 = F q6 q7^2 q8^4
S2 = F^2/q14
W2 = T q9 q10 q11 q12/(S32 S16 S8)
```

The higher power scales satisfy `S(2j)=Sj^2/q(14−log2(j))`
for `j=1,2,4,8,16`. Exact eighth-power comparison gives
`S2/W2 > 2^55`. The decimal values are approximately
`1.88376e7` and `3.43616e-10`. The Q11 comparison involving
`T6` is a later obstruction at baby `[4]`. The observed first
rejection depends on scale metadata, so changing the twenty
plaintexts cannot repair this schedule. Both the downstream
output error and alternative scale schedules remain unmeasured.
[Pinned recursion](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial.go#L109-L150)
· [Pinned scalar guard](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L947-L970)

## Degree-28 real scalar check

Over the full B272 real chart the normalized Chebyshev argument
has magnitude less than one. The sum of absolute original B268
coefficients of degrees 29 and higher is `4.605638e-8` rounded
upward. Adding the exact tail sum to the archived base enclosure
and propagating it through three applications of `4ε+2ε²`
gives a sine error below `3.176816e-6`. The sine remains inside
the `41/64` guard. Adding the archived fitted inverse error and
its Lipschitz propagation gives a bound below `0.000177025`.
All comparisons used rational arithmetic and the B272
enclosures. A backend trial must slice the original coefficient
array to 29 entries and check the resulting scale schedule and
complex accuracy. The bound covers the ideal real calculation.
[B268 coefficients](../../benchmarks/batch-268-stock-refresh-screen-raw.json)
· [B272 enclosures](../../benchmarks/batch-272-fused-inverse.json)

The source and receipt replay support a scoped rejection of the
tested native scale schedule. They leave the physical CtS,
encrypted residual join, performance and security of a revised
schedule open. This review performed no native rebuild or rerun.
