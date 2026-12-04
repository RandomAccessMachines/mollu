# Independent review of B287 upper-giant scale bound

The weighted certificate reproduces the frozen bound. With the
fixed low basis, public gain-product floor, width limit, first
inverse guard and f ≥ 24, the modeled upper-giant post-drop log
scale is at most 101059/8192 − (183/8)(f−24), hence below 13.
The bound is about 12.3363 at f = 24. It does not assert that this
upper bound is attainable. The selected B284 profile supplies a
nonvacuity check and has a modeled post-drop scale about 434.10.
[Frozen specification](../batches/287-upper-giant-spec.md) ·
[Selected B284 profile](../../benchmarks/batch-284-prime-scout.json) ·
[B286 stage derivation](../batches/286-cosine-rounding.md)

## Source and algebra checks

The fixed degree-28 cosine starts at Q13 and uses five levels.
The three backwards square-root scale updates give
T⁸ = F·q₆·q₇²·q₈⁴. The leading baby at Q11 is divided by q₁₁
and multiplied by T₈, which has scale S₈. The Q10 upper giant
then has scale T·q₉·q₁₀/S₁₆. Its q₁₀ drop leaves T·q₉/S₁₆.
With S₁₆ = F¹⁶/(q₁₃⁸·q₁₂⁴·q₁₁²·q₁₀), the logarithm
expands to the target expression, including a positive x₁₀
term from S₁₆. [Pinned giant operation order](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L193-L245) ·
[Stock backwards scale loop](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L48-L58)

For the degree-15 inverse at Q5 with output scale O, the
leading recursion first splits x⁸, then x⁴. Inherited
`MaxDeg=15` forces the leading degree-three child to split
again at x². The first baby has degree one, with scale
A = O·q₂·q₃·q₄·q₅/(S₈·S₄·S₂).
That baby uses the nonzero highest monomial coefficient
on the input power x, with scale F. The native strict
guard is F < A. Since S₂ = F²/q₅, S₄ = S₂²/q₄ and
S₈ = S₄²/q₃, this gives the negative exponent row
(q₂,q₃,q₄,q₅) = (−8,−16,−32,−64), F = 120 and O = −8
for (F/A)⁸. The selected B284 first inverse check records
baby 0, power 1 and both operands at Q5. Its ratio F/A is
about 0.9354229821. The Lean premise correctly relaxes
the strict guard to a weak inequality after dividing the log
row by eight. [Pinned lead recursion](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial.go#L82-L149) ·
[Pinned scalar accumulation rule](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L944-L975)

The width premise follows by multiplying the QP limit by
the reciprocal of F·q₁₄ ≥ 2²⁰·q₁₄,original and using a
lower enclosure for log₂(q₀·q₁·P₀·q₁₄,original).
The gain-product floor is an explicit model constraint.
It does not assert that a given public matrix has enough
precision. Distinct splitting primes imply that any
k-index subset has log sum at least the sum for the
k smallest eligible primes. Using a directed floor for
each prime yields a valid, slightly relaxed group lower
bound.

## Independent reconstruction

I trial-divided the first twelve primes in the splitting
progression. For each integer a, the exact inequalities
2ⁿ ≤ a⁴⁰⁹⁶ < 2ⁿ⁺¹ give n = ⌊4096·log₂(a)⌋ without
floating point. I recovered the fixed-product numerator
774143 and group numerators 65536, 136486, 214668, 459953,
628491 and 802772. The following elimination obtains the
weights by coefficient matching, independently of the
certificate implementer's weights.

```sh
python3.12 -B - <<'PY'
from fractions import Fraction as F
from itertools import count, islice
from math import isqrt, prod

indices = ((6,), (6,7), (6,7,8), (2,6,7,8,9,10),
           (2,3,6,7,8,9,10,11), (2,3,4,6,7,8,9,10,11,12))
target = (0,0,0,0,F(1,8),F(1,4),F(1,2),1,1,2,4,8)
residue = {j: 8-c for j,c in zip(range(2,14), target, strict=True)}
guard = F(residue[5], 8)
assert guard == 1
for j,k in zip(range(2,6),(1,2,4,8),strict=True):
    residue[j] -= guard*k
rev = []
for group,pivot in zip(indices[::-1],(12,11,10,8,7,6),strict=True):
    weight = residue[pivot]
    rev.append(weight)
    for j in group:
        residue[j] -= weight
weights = rev[::-1]
assert not any(residue.values()) and all(w>0 for w in weights)

def prime(n):
    return all(n%d for d in range(2,isqrt(n)+1))

def lower_log(a):
    integer = a**4096
    n = integer.bit_length()-1
    assert (1<<n) <= integer < (1<<(n+1))
    return F(n,4096)

first = list(islice((q for q in count(32769,32768) if prime(q)),12))
floors = [lower_log(q) for q in first]
group_bounds = [sum(floors[:len(g)]) for g in indices]
fixed = lower_log(prod((17179672577,9007199253921793,
                        562949952798721,9007199252840449)))
assert fixed == F(774143,4096)
assert [g*4096 for g in group_bounds] == [65536,136486,214668,459953,628491,802772]
correction = sum(w*b for w,b in zip(weights,group_bounds,strict=True))
assert correction == F(10155341,8192)
at_24 = 8*(430-fixed+24-20)+33-15*24-F(127,8)*24-correction
slope = 8-15-F(127,8)
assert at_24 == F(101059,8192) < 13 and slope == -F(183,8)
PY
```

I also ran the existing B287 `--verify` replay with Python
3.12.12 on macOS arm64. The reviewed Lean file SHA-256 is
`c959d9e30f21a0f30bc68cbf698c3f92d1505051e5a9c49cbe337eeae2643346`;
the exact certificate script SHA-256 is
`2607ed67b5b00c207fcba17785dd053893c4fe1863e667f197085f6b94b995dc`.
The Lean statement has each of the frozen premises, and its
two `linarith` conclusions correspond to the linear certificate
and f ≥ 24. I inspected the proof source and did not build
Lean or Nanoda as part of this independent replay.
[Lean statement](../../Mollu/ScalarScaleBounds.lean) ·
[Executable certificate](../../experiments/stories_b287_upper_giant.py)

## Disposition

Accept the conditional scale bound. It sets an upper limit
on headroom under the fixed schedule and width assumptions.
It provides no positive lower bound on any realized
rescale residue, propagated approximation error or decoded
complex error. Integer scalar encoding, agreement with the
native evaluator, and full encrypted precision remain
independent questions. A changed degree or ordering of
rescale operations requires a new scale model. The 430-bit
screen establishes neither concrete nor joint evaluation-key
security. No new FHE algorithm or measured runtime follows
from this arithmetic result.
