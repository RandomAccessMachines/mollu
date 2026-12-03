# Batch 094 independent review

All three shared-rotation profiles miss the fitted post-projection
`5e-4` gate at every sampled model pair in both key draws.
All 108 distinct inputs land in a bin allowed by the frozen
half-bin envelope. Under the tested profiles, shared extraction
is the binding precision failure before either conversion.
[Frozen protocol](../batches/094-masked-multivalue-lookup.md) ·
[Encrypted observations](../../benchmarks/batch-094-masked-multivalue-raw.json)

## Roster and arithmetic

I matched the raw receipt to the executable, Go source, dependency
lockfile, and fixture. I rebuilt the 611 table rows using independent
80-digit Decimal sigmoid evaluations and tied the integer words to
the B089 table digest. I parsed the pinned checkpoint and independently
computed the rotated query, both key positions, and output projections.
This recovers pairs `(425,259)`, `(282,421)`, `(478,375)`, and
`(427,172)` from the archived worst pair, the global absolute gap
maximum, and PCG64. All 32 fixed-point gap words agree exactly.
The largest difference in the head projection weights was
`1.11e-16`. I also rebuilt the 22 signed synthetic probes and the
six declared separate-rotation selections.
[Public fixture](../../benchmarks/batch-094-masked-multivalue-fixture.json) ·
[Underlying finite model](../../benchmarks/batch-089-two-token-lut.json)

The pinned evaluator uses LWE phase `b + Σᵢ aᵢsᵢ`. It starts the
accumulator at `X^(−MS(b))` and adds the negative rotation of an
active mask coordinate for each block. For signed realized address
`r`, the exact shared signal is `2^46 X^(−r)J` where
`J=Σᵢ Xⁱ`. The sign at coefficient `j` is positive precisely
when `floor((j+r)/N)` is even. With
`D_b=(1−X)F_b`, starting from the realized address leaves the exact
error `[ED_b]_0` in the extracted phase. For independently known
coefficients this is `E[0] D_b[0] − Σ_{i>0} E[N−i] D_b[i]` modulo
`2^64`. I checked these signs and the constant extraction on 33
wrapped addresses in a degree-eight schoolbook product. In the actual
run, the source decrypts the accumulator using the backend's
short-secret split product. The exact extracted large-secret word
dot independently agrees with the negacyclic constant residual for
both words in all 324 recorded executions.
[Pinned rotation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go) ·
[Go experiment](../../experiments/quantized/stories_masked_multivalue_test.go)

At the frozen shift, the nominal input word `L·2^18−2^49` selects
`floor(L/2^32)` under integer half-up switching. Adding the input
LWE phase error recomputes each recorded noisy phase-only address.
The signed switched bin is `floor(r/16)`. I checked both address
calculations and the selected table words in all 324 executions.
The maximum realized displacements from the nominal exponent were
nine and eight in draws zero and one. The selected bins satisfy
the envelope on each input. The pinned binary64 switch and the
independent half-up switch agree on every sampled input component.
Their definitions can diverge just below a tie. For example, the
word `18446181123756130303` at degree 8192 switches to zero in binary64
and 16383 using exact half-up arithmetic.

The affine replay uses decoded differences from the expected selected
row. If a table word `f` has circular phase residual `ρ`, its real
coefficient error is
`(center64(2^47·f+ρ)−2^47·f)/2^63`. This reconstructs the
decoded phase even when the observed output crosses the signed torus
boundary. Seven and ten one-digit probes wrap at least one output
in the two draws. The finite feature calculation uses exact rational
sums on the archived dyadic target values and projection weights.

## Independent result

| Gadget digits | Peak accumulator torus error, draws 0 and 1 | Peak shared affine error | Peak full sampled feature error |
| --- | --- | --- | --- |
| 1 | `5.457e−4`, `5.141e−4` | 14.4442, 15.4023 | 5.49090, 10.71289 |
| 2 | `4.741e−6`, `4.381e−6` | 0.806384, 0.395677 | 0.241247, 0.170391 |
| 6 | `1.772e−7`, `1.145e−7` | 0.025385, 0.021664 | 0.009325, 0.006344 |

The realized shared affine error would need to be at most
`9.68606e−5` for the recorded sensitivity and remaining margin.
The address-only error is at most `7.22484e−5` over the sampled
features. Even the smallest observed final feature peak
`9.84472e−4` exceeds the output gate. These figures isolate
arithmetic error after the realized address from the different bin
chosen by mask rounding.

The same-bank direct control at two digits has maximum affine errors
`4.07935e−5` and `2.94510e−5` across the six synthetic probes.
Those observations establish the value of separating the already
weighted lookup polynomials as a diagnostic control. The direct
path performs two rotations and the 410 MiB raw bank already exceeds
the 365 MiB hypothetical shared-key saving. Its six probes leave
complete model-pair precision open. At one digit, the direct
control also misses this affine margin. The serialized bank sizes
are 214,958,120, 429,916,200, and 1,289,748,520 bytes. The shared
timed spans exclude trusted phase diagnostics. Their CPU medians
are 51.319–51.751 ms, 79.818–79.957 ms, and 196.613–196.676 ms
per one-head shared lookup. The unreserved process supplies a
descriptive local cost. The full encrypted model and both bridges
remain outside this measurement. Eight sampled heads in one pair
share one key draw.

The compiled short secret uses 205 length-four blocks, each sampled
with at most one nonzero bit. Its coefficients alias the large
secret prefix. The BSK exposes encryptions of the corresponding
secret-dependent material. The numerical experiment uses public
probe inputs and disposable keys. It establishes neither uniform
precision nor security equivalence with CKKS. The shared lookup is
an application of existing multi-value bootstrapping.
[Pinned joint secret representation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor_key.go) ·
[Block-binary blind rotation](https://eprint.iacr.org/2023/958) ·
[Carpov construction and high-precision lookup](https://antonioguimaraes.org/publications/functional-bootstrap-tfhe/)

## Selected exact replay

The independent arithmetic below uses only archived tables and raw
phase observations. It checks the decisive signed address and
feature calculations without importing the production replayer.

```sh
python3 - <<'PY'
import json
from fractions import Fraction
from pathlib import Path

base = Path('benchmarks/batch-094-masked-multivalue')
fixture = json.loads(Path(str(base) + '-fixture.json').read_bytes())
receipt = json.loads(Path(str(base) + '-raw.json').read_bytes())
table = fixture['table']

def center(x, modulus):
    return (x + modulus // 2) % modulus - modulus // 2

for arm in receipt['arms']:
    decoded = {}
    wrapped = 0
    for p, o in zip(fixture['probes'], arm['observations'], strict=True):
        label, gap = p['label'], p['gap_word']
        assert label == o['label'] and o['masked_coefficient_count'] == 820
        assert center((gap * 2**18 + o['input_noise']) // 2**50, 16384) == o['phase_address']
        j = o['native_address'] // 16
        assert (gap - 2**35) // 2**36 <= j <= (gap + 2**35) // 2**36
        assert o['table_words'] == table[j + 305]
        assert o['native_residual'] == o['convolved_residual']
        expected = [word * 2**47 for word in table[j + 305]]
        actual = [center(word + err, 2**64)
                  for word, err in zip(expected, o['native_residual'], strict=True)]
        wrapped += int([a - e for a, e in zip(actual, expected)] != o['native_residual'])
        decoded[label] = Fraction(actual[0] * 2**40 + gap * actual[1], 2**103)
    peaks = []
    for pair in fixture['model_pairs']:
        errors = [decoded[label] - Fraction(target)
                  for label, target in zip(pair['probes'], pair['target'], strict=True)]
        peaks.append(max(abs(sum(Fraction(w) * error
                                 for w, error in zip(column, errors, strict=True)))
                         for column in zip(*pair['head_weights'], strict=True)))
    assert min(peaks) > Fraction(1, 2000)
    print(arm['draw'], arm['digits'], wrapped, float(max(peaks)))
PY
```
