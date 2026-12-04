# Batch 277 · Compact-P scalar isolation

The frozen N16384 profile with scale 2^23 stops inside the stock
Chebyshev evaluator before a sine output exists. It cannot yet
be used for the B272 coefficient-ready inverse RMS. The call
rejects a power term whose input scale exceeds its baby-step
accumulator's scale. It never reaches a native scalar accuracy
comparison or the degree-15 F40 polynomial.
[Frozen protocol](277-compact-scalar-spec.md) ·
[Raw execution](../../benchmarks/batch-277-compact-scalar.json)

One fresh dense uniform-ternary secret and the Lattigo default
Gaussian error sampler were used. Parameter construction, the
single Q14/P0 relinearization key, and encryption of the twenty
public points all succeeded. The key has 15 rows and a
62,919,136-byte uncompressed binary representation size reported
by the backend. This count excludes an unused Q15 limb. No
Galois, CKKS refresh, return or bridge keys were issued.
The parameter chain includes Q15 and has exact splitting auxiliary
prime 522450862081 and log₂(QP) ≈ 429.9999992572. This parameter
size is an ordinary table screen. The fresh input deliberately
bypasses CtS and never executes a B276 ciphertext.

## First discriminating obstacle

At input scale F, the stock wrapper computes a scale T for the
degree-63 cosine before the three double angles. Its backwards
scale recurrence gives T⁸ = F q₆ q₇² q₈⁴. Let Sⱼ denote the
rescaled Chebyshev power's scale. The stock Paterson–Stockmeyer
split has base eight and processes high subpolynomials first.
The independent split replay includes the additional recursion
triggered by the largest degree inherited by the leading
quotient. The first two baby steps use constants. At baby
index two, the first power is T₂ with nonzero coefficient
`8(c58−c62)`. The input scale is S₂=F²/q₁₄ and the Q12
accumulator scale is T q₉ q₁₀ q₁₁ q₁₂/(S₃₂ S₁₆ S₈).
Exact eighth powers show a gap greater than 55 bits. The
raw Go error is
`cannot EvaluatePolynomialVectorFromPowerBasis: polynomial[2]: cannot MulThenAdd: op0.Scale > opOut.Scale is not supported`.
This guard depends on the public scale schedule and is the
same for every encoded value.

The initial analytic attribution identified a real inequality
at Q11 for a T₆ term. Independent review located that term in
baby index four. The later inequality alone requires an
integer log₂ F of at most 21 for the frozen chain. Both
inequalities are necessary checks on this schedule. An
encrypted execution at lower scale has not been tested.
[Stock EvalMod scale schedule](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L48-L74) ·
[Polynomial simulation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial_evaluator_sim.go#L42-L82) ·
[Scalar accumulation guard](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L944-L975)

## A shorter scalar shape survived an exact screen

Keeping just the first 29 entries of the original degree-63
Chebyshev array removes both tiny coefficients at the
obstructing powers. On the complete B272 real chart, the
Chebyshev argument stays inside `[-1,1]`. The omitted
coefficients' absolute sum is less than `4.606e-8`.
Adding that exact tail at the base and propagating through
all three double angles bounds the sine error by
`3.17682e-6`. The original guarded F40 inverse fit then gives
ideal real inverse error at most `0.000177025`, below the
existing `5e-4` scalar gate. This is an exploratory choice
of cut, with no native run on the changed polynomial.
[Original coefficient and fit bounds](272-fused-inverse.md)

This saves one modeled level in the cosine. With the same
one-level CtS, Q1 output and the 13 smallest new N16384 primes,
the original P0 now fits below `2^422` in the ordinary
parameter size screen. These smallest primes define favorable
geometry. They do not supply an arithmetic schedule or a
qualified security level. Checking the complete stock
baby-step scale schedule on the truncated polynomial is the
next inexpensive falsifier. An actual evaluation must load
an array of length 29 to change the backend's reported degree.

## Reproduction

Source revision `8c1a55ba3c512a526ea4d96ca1d3a96574b86fee`,
macOS 27.2.1 arm64 with Go 1.25.2, Lattigo v6.2.0.
Fresh keys and ciphertexts are intentionally nondeterministic.
The native driver checks the raw cosine and F40 receipt hashes
before sampling. It emits an API failure as a diagnostic result
and returns without reporting a numerical pass. The one native
scout ran in a cooperative CPU1 lease. No timing is reported.

```sh
python3 tools/research_resources.py run --owner mollu-b277 --kind experiment \
  --cpu 1 --ram-mib 2500 --wait-seconds 5 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B277_RESULT="$PWD/scalar-277.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 \
  -v -run '^TestB277CompactScalar$'
```

The exact scale arithmetic, compact basis, and degree-28
analytic check can be replayed without an evaluation key.

```sh
python3.12 -B -m experiments.replay_b277_compact_scalar
```
