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
Baby index two belongs to the upper 32 quotient's lower 16
remainder and that remainder's upper eight quotient. The actual
Q11 baby accumulator has scale T q₉ q₁₁/(S₃₂ S₈).
The first nonzero power used at that baby is T₆. The stock
power split uses 6 = 3+3 and 3 = 1+2, hence
S₆ = F⁶/(q₁₄² q₁₃² q₁₂).

The exact eighth-power comparison below shows that the operand
scale exceeds the output scale. Their approximate log₂ values
are 29.37918 and −31.95331, respectively, with over 61 bits
between them. The raw Go error is
`cannot EvaluatePolynomialVectorFromPowerBasis: polynomial[2]: cannot MulThenAdd: op0.Scale > opOut.Scale is not supported`.
The guard depends on scale bookkeeping and remains the same for
each of the twenty encoded values. Satisfying this one guard
requires at most 21 for an integer log₂ F in this schedule.
That necessary condition alone does not qualify a lower scale.
No new scale was tested.
[Stock EvalMod scale schedule](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L48-L74) ·
[Polynomial simulation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial_evaluator_sim.go#L42-L82) ·
[Scalar accumulation guard](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L944-L975)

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

The independent scale arithmetic and the exact compact basis can
be checked without a Go run or an evaluation key.

```sh
python3 -B - <<'PY'
import hashlib
import json
from fractions import Fraction
from itertools import count, islice
from math import prod
from pathlib import Path
from experiments.projected_trace_storage_screen import prime64

raw = Path("benchmarks/batch-277-compact-scalar.json").read_bytes()
assert hashlib.sha256(raw).hexdigest() == (
    "e7ef9b17f627742d6711e86252836da4222a2cdb905849991abde63fbb253a41"
)
receipt = json.loads(raw)
q = receipt["q"]
p, = receipt["p"]
assert q[:2] == [36028797017456641, 9007199253921793]
assert q[2:] == list(islice((n for n in count(32769, 32768)
                            if prime64(n)), 14))
ceiling = (2**430-1) // prod(q)
assert ceiling == 522451131083
assert p == next(n for n in range(ceiling-(ceiling-1)%32768, 0, -32768)
                 if prime64(n))
assert int(receipt["qp_product"]) == prod(q) * p < 2**430
assert receipt["status"] == "stock_sine_api_failure"
assert "polynomial[2]" in receipt["api_error"]

def scale_ratio8(log_scale):
    f = 2**log_scale
    scales = {1: Fraction(f)}
    for used, power in enumerate((2, 4, 8, 16, 32)):
        scales[power] = scales[power//2]**2 / q[14-used]
    six = Fraction(f**6, q[14]**2*q[13]**2*q[12])
    target8 = f*q[6]*q[7]**2*q[8]**4
    baby8 = target8 * (q[9]*q[11]/(scales[32]*scales[8]))**8
    return six**8 / baby8

assert receipt["input_scale"] == 2**23
assert scale_ratio8(23) > 2**(8*61)
assert scale_ratio8(21) < 1 < scale_ratio8(22)
PY
```

The next useful check is to model every baby-step scale guard
and the output scales of both pinned polynomials before issuing
another key. Price only genuinely feasible scale schedules, then
test whether their fixed precision can support the paired B276
input and one-limb CtS. B277 closes this particular 2^23 profile.
