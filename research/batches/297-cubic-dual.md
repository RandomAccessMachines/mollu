# Batch 297 · An exact dual rules out the cubic bypass

A cubic T1 weight is insufficient under the fixed
Chebyshev branches, even when the even path is allowed
an arbitrary real polynomial of degree at most 14.
Twenty necessary output inequalities imply a strictly
negative upper bound on zero. The contradiction is
checked with exact rational arithmetic.
[Frozen contract](297-cubic-dual-spec.md) ·
[Exact certificate](../../benchmarks/batch-297-cubic-dual.json) ·
[Independent review](../reviews/batch-297-independent.md)

## Model

At each public input let t be the exact F24 encoded
input and w its original stored T2. Permit any real
coefficients in the candidate
$y=A(w)+t B(w)$ with degree limits 14 and 3. Using the
normalized words rescales coefficients by positive
constants and spans the same functions. The ideal
suffix is three original double angles followed by
the archived degree-15 F40 polynomial. Keep each
input in the original monotone Chebyshev branch and
the output of those angles in the declared F40 chart.

The earlier slope bound proves degree three is
necessary in this tuple model. The present test also
checks the amplitudes that the suffix demands. Each
input with tolerance 5e-4 permits an interval of
cosine values within its branch. An outward endpoint
therefore yields a linear inequality in the 19 unknown
coefficients. The derivative enclosure from B296
establishes the required orientation on each branch.
[B296 degree bound](296-preangle-bypass.md)

## Exact infeasibility

A binary64 solver proposed 20 active inequalities
from 1,320 public fixtures. Its minimum reported
cosine slack was about 4.935e-6. The exact checker
does not use that solver or its floating-point weights.

The checker verifies that each dyadic cosine point
lies in the correct branch using nested square-root
enclosures for the branch cuts. It evaluates the
entire F40 suffix exactly and compares it with the
clear target using a directed square-root bound. The
chosen endpoints are on the outward side of the
permitted intervals. It then solves the coefficient
annihilation system over the rationals. All twenty
weights are strictly positive. After normalizing
them to sum to one, all 19 coefficient columns cancel
exactly and the weighted upper bound is about
−4.9331853e-6. The verifier checks the stronger
requirement of an exact bound below −4.9e-6.

Since any qualifying decoder must obey these twenty
inequalities, the contradiction rejects the fixed
degree and branch contract on a subset of the chart.
It grants exact arithmetic and arbitrary real
coefficients, so the result is independent of backend
rounding or a specific polynomial factorization. It
does not exclude higher degree, a change to branch
assignment, or a contribution that joins T1 after
folding. This batch runs no encrypted evaluator and
has no measured runtime or security result.

```sh
python3.12 -B -m experiments.stories_b297_cubic_dual
```
