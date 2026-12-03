# Independent review of Batch 096

The recorded carry and degree obstruction hold for the frozen
phase-only and full-mask models. I reproduced the archive byte for
byte and built a separate exact oracle for the prime chain, the
66 signs, the rounding residue and the raw key geometry. The work
used Python standard-library integer and rational arithmetic.
[Frozen return model](../batches/096-torus-carry-return.md) · [Exact receipt](../../benchmarks/batch-096-torus-carry.json)

## Chain and codec

The first 20 entries of the proposed 21-prime Q chain match the
Batch 082 qualification receipt exactly. The additional entry
`17185570817` is the new level-20 limb in the Batch 089
counterfactual. The ordinary P entry is `4503599627763713` in both
archives. Trial division of each `q−1` and Pocklington checks
validated all 22 distinct primes. Each is 1 modulo 65,536.
The Batch 096 runner checks the archive hash, product, split
congruence and distinctness. The independent primality check
strengthens that replay. The full 21-prime profile remains a
modeled profile. Batch 082 supplies an executed predecessor
chain with 20 limbs.
[Batch 082 qualification](../../benchmarks/batch-082-first-layer-qualification.json) · [Batch 089 proposed chain](../../benchmarks/batch-089-two-token-lut.json)

The level-14 destination is the product of the first 15 Q
primes. Its base-two logarithm is approximately
`525.3561958401402`. The intercept word scale is `2^16`
integer words per unit and the torus step is `2^-17) per
word. Thus the encoded phase `φ/M` is half the intercept.
The centered carry counterexample has signed torus phase
`−2` and lifted phase `M−2`, with the latter well within the
centered destination interval. Their difference is exactly
one torus turn, or two real intercept units.

An additive group map sends the generator of order `2^64`
to an element whose order divides both `2^64` and the odd
destination product. Its image is zero. This covers additive
word relabeling without extra state.

For proportional switching, write the signed lifted sum
as `φ+kM`. Rounding the components after multiplication by
`Q/M` gives `Qφ/M+kQ+ρ`, where the sum of rounding
residuals has `|ρ|≤(1+||s||₁)/2`. Centering at the
destination has the same circular interpretation for
arbitrary phases. The witness phases stay away from the
centered endpoints, so the centered integer equality also
holds there. I checked the maximum error of `65/4` destination
units using exact rational nearest rounding. The intercept
scale is `Q/2`, with log scale about `524.3562` against the
required 34. Lowering proportionally to a smaller prefix
keeps the scale-to-modulus ratio. The level-14 handoff still
needs a carry or scale correction.

## Alternation and depth

For each integer k from −16 to 16, choose a body of
`±M/4` and place `sign(k) M/4` at `4|k|` active secret
positions. The body and every mask word are centered. The
unwrapped phase divided by M visits `k−1/4` then
`k+1/4`. The true normalized phases are −1/4 and +1/4,
respectively. The first and last lifts are −65/4 and +65/4.
Since the permitted error is strictly less than 1/4, the
real polynomial has opposite nonzero signs in each adjacent
pair. Continuity gives 65 distinct real roots. The strict
inequality matters. At equality, the zero polynomial meets
the tolerance on this roster.

Starting from the scalar phase and constants, multiplication
doubles the highest reachable polynomial degree at most once
per layer. Addition, linear slot maps and public scaling
preserve that bound. The permitted six layers from Q20 to
Q14 imply degree at most 64. The lower bound therefore
excludes the specified ordinary real decoder under full
mask coverage and an active binary secret of weight at
least 64. The argument includes its generous assumption that
phase assembly arrives at level 20. The per-intercept
requirement, full-mask domain, scalar input and real error
metric all matter. A typical-mask guarantee, a structured
joint return with encrypted side information, other scale
schedules and a fresh bootstrap lie outside this experiment.

## Key accounting and precedent

Charges of `4·820·8192` expanded 64-bit coefficients give
205 MiB for a one-digit torus bank. With fifteen destination
limbs, the same expanded geometry gives 3,075 MiB. The
modeled CKKS difference uses caps `20→15` for relinearization
and `19→14` for each of three rotation identities. Charging
`2·32768·8·(L+1)(L+2)` bytes per cap L gives 365 MiB
gross, leaving 160 MiB after the one-digit torus bank.
These numbers price the stated layouts. Actual allocation,
compression, a keyed alternative and joint security are open.

The primary materials support the precedent distinctions.
CHIMERA combines modular reduction and Fourier slot conversion
and initially returns the periodic complex exponential.
PEGASUS publishes an encrypted packed secret for partial
decryption and then applies modular reduction. Pinned
OpenFHE uses Chebyshev series and three square-and-double
rounds in the return evaluator. Its supported coefficient
range is documented for input LWE dimension at most 2,048.
HERMES explicitly performs HalfBTS after base-modulus
packing and ring switching. These constructions have
interfaces outside the simple relabeling and fixed-depth
scalar decoder tested here.
[CHIMERA §4.1](https://www.degruyterbrill.com/document/doi/10.1515/jmc-2019-0026/html) · [PEGASUS §IV](https://eprint.iacr.org/2020/1606.pdf#page=7) · [OpenFHE v1.4.2 return source](https://github.com/openfheorg/openfhe-development/blob/v1.4.2/src/pke/lib/scheme/ckksrns/ckksrns-schemeswitching.cpp#L1429-L1500) · [HERMES §5.1](https://opencryptology.org/2023/1244/versions/20260428T172000Z.pdf#page=25)

## Independent verification

```sh
set -o pipefail
python3 -m experiments.stories_torus_carry \
  --b089 benchmarks/batch-089-two-token-lut.json \
  | diff - benchmarks/batch-096-torus-carry.json
python3 - <<'PY'
from fractions import Fraction
import json
from math import gcd, prod
from pathlib import Path

def load(name):
    return json.loads((Path('benchmarks') / name).read_bytes())

def prime_factors(m):
    out = set()
    d = 2
    while d*d <= m:
        if m % d == 0:
            out.add(d)
            while m % d == 0:
                m //= d
        d += 1
    return out | ({m} if m > 1 else set())

b82 = load('batch-082-first-layer-qualification.json')
b89 = load('batch-089-two-token-lut.json')['counterfactual_raw_cap_comparison']
b96 = load('batch-096-torus-carry.json')
q = b89['hypothetical_q_for_native']
p = b89['ordinary_one_p']
assert q[:20] == b82['q'] and [p] == b82['p'] and len(set([*q,p])) == 22
bases = [6,3,3,15,10,3,3,11,3,5,22,7,3,3,3,3,3,3,11,21,3,3]
for a, prime in zip(bases, [*q,p], strict=True):
    assert prime % 65536 == 1 and pow(a, prime-1, prime) == 1
    assert all(gcd(pow(a, (prime-1)//r, prime)-1, prime) == 1
               for r in prime_factors(prime-1))
Q, M = prod(q[:15]), 2**64
assert Q == int(b96['destination']['q'])
phase, error = [], []
for k, n, word, body, lift4, wanted in b96['real_phase_only_polynomial']['samples']:
    body, word, wanted = map(int, (body, word, wanted))
    actual = body + n*word
    assert Fraction(actual, M) == Fraction(lift4, 4) == k + Fraction(wanted, M)
    assert abs(wanted) == M//4 and actual % M == wanted % M
    phase.append((lift4, wanted))
    switched = round(Fraction(Q*body, M)) + n*round(Fraction(Q*word, M))
    error.append(abs(switched-Fraction(Q*actual, M)))
assert len(phase) == 66
assert all(a < b and u*v < 0 for (a,u),(b,v) in zip(phase, phase[1:]))
assert max(error) == Fraction(65, 4)
print('Verified all primes and 66 alternating witnesses')
PY
```
