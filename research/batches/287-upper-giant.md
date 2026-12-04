# Batch 287 · Reallocating stock primes cannot buy a high-scale upper giant

Under the same strict stock schedule and priced public
geometry, the log₂ scale after the upper-giant Q10 drop is
at most `101059/8192` at F = 2²⁴ and decreases under this
bound as F increases. The bound stays below 13 throughout
the allowed range F ≥ 2²⁴. This rules out a proposed way to
obtain that stage scale by moving width among the primes.
It is a capacity bound. The amount of physical scale
necessary to meet the decoded error gate remains open.
[Frozen statement](287-upper-giant-spec.md) ·
[Exact receipt](../../benchmarks/batch-287-upper-giant.json) ·
[Independent derivation](../reviews/batch-287-independent.md)

The bad Q10 lowering in B286 kept the upper output at a
scale of about 434. With the same stock giant/power ordering,
the underlying scale is T·q9/S16 with
`T^8 = F·q6·q7²·q8⁴` and
`S16 = F^16/(q13^8·q12^4·q11²·q10)`.
Raising F with unchanged output and gain budgets cannot freely
raise this scale. Write lowercase xj for log₂ qj, f for log₂ F,
and z for the log₂ inverse output scale. The stock first
inverse baby gives the necessary guard
`15f ≤ x2+2x3+4x4+8x5+z`. Multiplying the width constraint by
eight, adding that guard and subtracting six weighted
distinct-prime subset minima produces the upper giant's
logarithm. The subset weights are `1/8, 1/4, 1/2, 1, 2, 4`.
The constant uses exact 4096th-power log floors.
[Integer certificate](../../experiments/stories_b287_upper_giant.py) ·
[Stock scale recurrence and observed data](286-cosine-rounding.md)

Lean proves the stated real linear implication in
`Mollu.ScalarScaleBounds.upper_giant_log_bound`.
The executable certificate separately checks the archived
eighth-power guard row, prime floors and coefficient
balance. The bridge from the real scale stated by Lean to
all native executions remains conditional on the stock
strict scale and representation model. The result neither
bounds a different evaluator nor measures native precision,
security, throughput or memory.
[Lean source](../../Mollu/ScalarScaleBounds.lean)

```sh
python3.12 -B experiments/stories_b287_upper_giant.py --verify
bash tools/verify.sh
```

The exact search direction changes. Compare a small
roster of even Chebyshev factorizations with splits at
12 and 14. Reuse the exact original polynomial and model
the changed power bases, last multiplication, key switches
and all rescale errors in the B286 transparent subring at
the current basis and precision contract. The unrounded
identities qualify only the construction of the comparator.
A native candidate first needs actual guard and rounding
headroom across the public chart.
