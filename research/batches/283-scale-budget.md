# Batch 283 · The fixed wider-energy endpoints exclude higher stock scales

At B281's fixed q0, q1, CtS prime and P0, a strictly executable
stock schedule for the B282 polynomial needs at least
`3748711/15360` bits across the twelve scalar primes at
`F >= 2^24` and inverse output scale at most `2^33`. The
existing ordinary modulus size screen leaves at most
`61697/256` bits. Thus rearranging or replacing the middle
primes with other distinct splitting primes cannot qualify
this fixed-endpoint profile. The certificate leaves other
modulus endpoints and other scale schedules open.
[Frozen claim](283-scale-budget-spec.md) · [Exact receipt](../../benchmarks/batch-283-scale-budget.json)

The scope is the shortened stock cosine, three standard
double angles and B272's degree-15 inverse on Q13 through
Q1. Each ratio of an input power scale to a baby-step
accumulator scale is a monomial in the primes, input scale
and requested output scale after raising it to its eighth
power. The fixed recursion multiplies and divides by primes
and power scales. Its only fractional exponents come from
the three backwards square roots. The exponent matrix
can therefore be recovered by evaluating unit log
directions. The executable checks that matrix against
the exact ratios on the actual B281 primes at three scale
pairs. The original B278 receipt is unchanged.
[Scale oracle](../../experiments/stories_b278_short_scale.py) ·
[Exact certificate](../../experiments/stories_b283_scale_budget.py)

With logs ordered by scalar prime, then inverse output,
combine the nonstrict relaxations of the 22 scalar guards,
the per-prime minimum of 16 bits, and the two output
bounds. The archived nonnegative weights have an exact
left-hand sum of one for every scalar prime and zero for
the output scale. Their right-hand sum grows by `209/48`
bits per unit of `log2 F`. The fixed-endpoint bound also
retains the excess above 16 in the positively weighted
individual prime inequalities. Twelve distinct N16384
splitting primes have ordered logs at least those of the
first twelve eligible primes. Assigning the smallest of
those values to the largest weights gives a valid
rearrangement lower bound. Its correction is at least
`373607/15360` bits, with each prime log rounded down by
comparing exact integer powers at 1/256-bit granularity.
The same directed arithmetic rounds the available budget
up. At the smallest included scale, the gap exceeds three
bits and grows with F.

The requested output cap leaves a three-bit product-scale
margin relative to the retained residual scale `2^51` and
approximately `2^87` of Q1. It is a model constraint.
The comparison does not include backend equality-branch
promotions, native precision, cryptographic security or
actual multiplication noise. B282's transparent and
encrypted failure at `2^20` motivates the attempted
increase. It does not prove that any particular larger
scale is necessary or sufficient. [B282 native rejection](282-fresh-scalar.md)

Before another native draw, change the fixed basis or the
schedule. The top prime is a directly priced degree of
freedom. Below the stock gain cap and with fixed q₀, the
initialized gain is proportional to F and the encoding scale
to the top prime. Increasing F while lowering that prime by a matching
factor preserves this public coefficient scale in the ideal
matrix and frees bits for the scalar primes. Search only a
small frozen roster and first check exact guard feasibility
and the public CtS round-trip. Native transparent cosine
and double-angle readouts must then validate the actual
precision profile. [B278 zero-encoding control](278-short-scale.md) ·
[B281 priced nonzero transform](281-wide-energy.md)

```sh
python3.12 -B experiments/stories_b283_scale_budget.py --verify
python3.12 -B experiments/stories_b278_short_scale.py --check benchmarks/batch-278-short-scale.json
```

The exact standard-library replay passed on Darwin ARM64
with Python 3.12.12. The certificate checker needs no LP
solver, keys or ciphertexts.
