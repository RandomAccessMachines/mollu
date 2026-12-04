# Batch 284 · A smaller transform prime makes the stock scale guards feasible

Four frozen prime orders satisfy all 22 strict stock scale
guards on the B281 coefficient chart at F = 2²⁴. The selected
order minimizes the exact QP product in that roster. Its width
lies in [429.5625, 429.56640625) bits. The CtS-only prime
`35184372121601` is the least eligible splitting prime that
preserves the ideal public gain-times-encoding-scale product.
The old value was `562949952798721`. Q0, Q1 and P0 are
unchanged. The scalar arithmetic model reaches Q5 after the
three angles and Q1 at the requested inverse scale 2³³.
[Frozen roster](284-prime-scout-spec.md) ·
[Exact receipt](../../benchmarks/batch-284-prime-scout.json) ·
[Independent review](../reviews/batch-284-independent.md)

The exact checker uses the B283 eighth-power scale ratios.
For each frozen order of the ten smallest admissible primes,
the dependent high primes q5 and q13 are increased to the first
splitting primes above the exact strict-guard thresholds.
The least-QP row has maximum operand-to-accumulator scale
ratios approximately 0.999307314 for the cosine and
0.935422982 for the inverse. Those ratios check operation
admission. They leave approximation, integer multiplier
resolution and actual decoded errors open. The exact
product-size screen leaves cryptographic security open.

The one-bit larger input scale is excluded in the same family.
Let f = log₂ F. Preserving the B281 public product lets
the smaller top prime return at most f−20 bits to the scalar
budget. B283 then gives the two necessary bounds

```text
scalar width ≤ 61697/256 + f − 20
scalar width ≥ 3748711/15360 + (209/48)(f − 24).
```

Their combination implies f ≤ 1251029/51520, about 24.2824.
F = 2²⁵ exceeds the allowed width by at least 36971/15360
bits. This is conditional on the unchanged guards, the 2³³
inverse output bound, the B281 base and the public product
floor. Different precision objectives or arithmetic schedules
leave the model. [B283 fixed-endpoint certificate](283-scale-budget.md)

```sh
python3.12 -B experiments/stories_b284_prime_scout.py --verify
```

The exact replay is standard-library Python. The experiment
generated no keys or ciphertexts. B285 subsequently tested the
selected native geometry and failed the scalar precision gate.
[Native follow-up](285-scalar-trace.md)
