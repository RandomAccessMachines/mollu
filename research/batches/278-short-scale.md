# Batch 278 · Short cosine clears scalar guards at low scales only

The shortened degree-28 cosine followed by the original F40
inverse passes the exact stock scale replay at F = 2¹⁸, 2¹⁹
and 2²⁰ on the minimum 13-appended-prime geometry. The stock
one-factor CtS path at those scales cannot feed the scalar
schedule. Its encoded public diagonal bank is entirely zero.
No full encrypted candidate qualifies for key issuance in this
geometry with the frozen stock scale placement.
[Frozen protocol](278-short-scale-spec.md) ·
[Exact receipt](../../benchmarks/batch-278-short-scale.json)

## Scale and modulus replay

Use N16384, Q0/Q1 and the thirteen least compatible appended
primes, with the original P0 = 9007199252840449. The actual
largest appended Q prime is 3735553, used by CtS at Q14.
The exact QP product passes the existing ordinary table screen,
with log₂(QP) about 421.996679. Security with evaluation-key
exposure remains open.

The polynomial-only replay starts at Q13. It models eleven
ordered baby-step scalar comparisons per polynomial and checks
the scale equality of executable giant joins for every
strictly feasible stage. The lead recursion reproduces B277's
observed cosine failure at baby 2, Q12 and T2 under the original
Q geometry and input scale. At the new scales admitting both
polynomials, the cosine finishes at Q8, the double angles
reach Q5 at F, and the F40 polynomial reaches Q1 at F.
[Exact scale simulator](../../experiments/stories_b278_short_scale.py) ·
[Prior native comparator](277-compact-scalar.md)

| log₂ F | Degree-28 cosine | F40 at Q5, conditional on the prior stage |
|---:|---|---|
| 18 | All eleven guards pass | All eleven guards pass |
| 19 | All eleven guards pass | All eleven guards pass |
| 20 | All eleven guards pass | All eleven guards pass |
| 21 | All eleven guards pass | First baby, x term scale exceeds accumulator by ≥2¹⁰ |
| 22 | All eleven guards pass | First baby, x term scale exceeds accumulator by ≥2²⁴ |
| 23 | First baby, T4 scale exceeds accumulator by ≥2²⁰ | First baby, x term scale exceeds accumulator by ≥2³⁸ |

The guards compare positive eighth powers using exact rational
arithmetic. Eighth powers handle the three square roots in
the stock backwards scale recursion without numerical
rounding. Margins in the table are rounded down to integer
binary exponents. The artifact preserves the order and
margins of all checks, including the conditional F40 replay
at F = 2²³ that would be unreachable in the full schedule.
The ideal approximation bound for the degree-28 truncation
is below 0.000177025. The passes reported here establish
scale feasibility for the simulated polynomial schedule.
Plaintext coefficient quantization, backend scale rounding,
encryption noise, and complex CKKS accuracy are untested.
[B277 real scalar truncation bound](277-compact-scalar.md#shorter-cosine-witness)

## Public CtS obstruction

A separate public Go probe used the pinned stock `dft.GenMatrices`
and `dft.NewMatrixFromLiteral` at N16384, LogSlots 4,
`RepackImagAsReal`, with one factor at Q14 and the exact Q/P
basis above. Its scale initialization is `F/(18*q0)`, which
is the stock `qDiv/(K*QDiff)` for these values of F. Each
profile at log₂ F = 18–23 produces sixteen encoded diagonals
whose 3,932,160 Q words and 262,144 P words are all zero.
The largest unencoded slot amplitude is about 5.053e-14 at
F = 2²⁰ and 4.042e-13 at F = 2²³. With F = 2⁵⁵, the same
public probe yields nonzero words in both bases. That positive
control checks the encoder and word inspection.
The zero linear map rules out this exact stock combination of
gain location and modulus schedule before ciphertext processing.
It does not rule out a different gain placement, a revised
scale budget, or other approximation circuits.
[Stock CtS gain initialization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L167-L198) ·
[Stock diagonal encoding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go#L163-L216)

The isolated Go preflight source and output are available at
`.check/b278-cts-public/{main.go,receipt.json,run.log}` in
the canonical Mollu workspace. Its raw JSON SHA-256 is
`15e56514a75332b46ef1d9d6e41fc065c31857f472779b93a0790c3011ab3111`.
It generated no encrypted operands or keys.

## Reproduction and decision

Freeze `4ede03adc6c4b10397efb52ce4d7b2f30c4ea415`.
Independent source revision for the scale replay `4ef49d6`.
The archived exact replay was checked on macOS arm64 with
Python 3.12.12 and 3.9.6. The public Go probe used pinned
Lattigo v6.2.0. There is no performance measurement.

```sh
python3.12 -B experiments/stories_b278_short_scale.py \
  --check benchmarks/batch-278-short-scale.json
```

Before issuing a full bank, test an independently priced
normalization boundary that lets the CtS diagonal use meaningful
integer words while preserving both the scaled coefficient
coordinate and a qualifying F for the scalar schedule. A retag
requires a proof that it preserves the encoded value entering
the stock evaluator. If it needs an additional rescale, charge
its limb and actual key implications.
