# Batch 283 · Independent fixed-endpoint scale budget review

The exact certificate at `728b779cf46e2d64018c183b1bc3266a7f8d6dea`
replays, and the B278 scale archive remains unchanged under
the new check. I derived the two weighted evaluator guards
directly from the pinned power and baby-step schedules. The
certificate receipt SHA-256 is
`4e9e9bc01611f2a28aa761c80c78dd00687a576e2a9875694fa4d62314dc94b2`.
[Frozen statement](../batches/283-scale-budget-spec.md)
· [Receipt](../../benchmarks/batch-283-scale-budget.json)

Write `xj=log2(qj)`, `f=log2(F)` and `z=log2(output scale)`.
The second cosine baby follows the leading `T16` quotient's
`T8` remainder. The scale of its `T6` operand uses the stock
split `6=3+3` with `3=1+2`. Its coefficient is `2(c22−c26)`
and is nonzero. The second inverse baby uses the monomial
`x` term originally at degree 13. That coefficient is also
nonzero. Relaxing strict operand-below-accumulator checks
to nonstrict checks and multiplying the log comparisons by
eight gives, respectively,

```text
x6+2x7+4x8+8x9+16x10+24x11+48x12+80x13 >= 175f
8z+8x2+16x3+32x4+48x5 >= 104f
```

Weights `1/80` and `1/48` yield a positive slope `209/48`
on `f` and weight `1/6` on `z`. Each prime log is left
with a nonnegative residual weight before the total width
is summed. The comparison with `z≤33` cancels the output
column by weighting `−z≥−33` with `1/6`. It uses no lower
bound on `z`.

Sorting those residual weights in decreasing order against
the smallest eligible prime logs in increasing order gives
their smallest allowed contribution. The directed floors
are certified by exact `q^256`, and trial division reproduces
the twelve selected splitting primes. This gives the exact
lower width `3748711/15360` at `f=24`. Larger input scales
raise that lower width. The fixed modulus product gives the
directed upper width `61697/256`. The gap is
`46891/15360`, greater than three bits. Leaving `z` variable
instead yields the necessary `z>131371/2560` at `f≥24` under
the same total modulus screen and strict schedule.

The result excludes the declared exact scale schedule with
those fixed endpoints and scale bounds. The guard relaxation
keeps the same scale formulas and excludes the backend's
separate equality promotions. Other endpoints, schedules,
lower input scales and the accuracy of native arithmetic
remain separate questions. This review used exact arithmetic
and source inspection without native execution.

```sh
python3.12 -B experiments/stories_b283_scale_budget.py --verify
python3.12 -B experiments/stories_b278_short_scale.py \
  --check benchmarks/batch-278-short-scale.json
```
