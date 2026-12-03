# Batch 097 independent review

The four-rotation degree-1024 layout is faster in the paired local
CPU observations and uses one quarter of the raw blind-rotation
bank of the interleaved degree-4096 layout at the same gadget depth.
Every measured model feature passes the `5e-4` gate in both
layouts. One short ciphertext in draw one selects a bin outside
the analytical address envelope in all four arms. The three-digit
degree-1024 arm clears both measured noise conditions in both
draws. The frozen address condition remains unmet.
[Frozen protocol](../batches/097-interleaved-cubic-lookup.md) ·
[Raw encrypted observations](../../benchmarks/batch-097-interleaved-cubic-raw.json)

## Alignment, keys, and decoded output

For the small ring let `F_k(Y)` be the four signed, repeated
coefficient tables. The larger ring stores
`Σ_{k=0}^3 X^k F_k(X^4)`. Mapping `Y` to `X^4` preserves
`Y^1024 = −1`. A rotation by `−4r` acts separately on the
four grades, so coefficient `k` is the constant coefficient
of `Y^(−r) F_k(Y)` with its ordinary negacyclic sign. Both
layouts use a coarse exponent `r` obtained by summing the
rounded body and the rounded active mask coordinates. The large
backend multiplies each component exponent by four because its
input torus word is already an exact multiple of `2^53`. The
backend assertion checks that identity across every evaluated
ciphertext, including all its mask words.
[Go evaluation and phase checks](../../experiments/quantized/stories_interleaved_cubic_test.go)

In the pinned backend, the large LWE secret and coefficient GLWE
secret share backing storage. The short LWE key is a view of its
first 820 words. The copy into the large short key therefore
updates the large GLWE coefficients, with its freshly sampled
tail intact. The explicit rank-one Fourier transform then
rebuilds the changed secret through the same operation used by
the backend's whole-key transformer. This avoids leaving the
bank issuer or GLWE diagnostics on a stale Fourier key. Within
a draw and layout, both gadget banks use that realized secret
with newly sampled bank error. Across layouts the small and
large secrets share the short input secret. Joint security for
these distributions and the two degrees remains unverified.
[Pinned backing-array representation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor_key.go) ·
[Pinned secret transform](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/fft_glwe_conv.go)

The encrypted runner checks the exact large-secret dot for
each returned LWE sample against the corresponding GLWE phase
coefficient. I checked the archive, fixture, binary and current
source hashes and matched all 432 recorded rows to the frozen
roster. The four arms of each draw share the same input hashes,
noisy phases and realized coarse addresses. The secret keys
and mask words themselves are absent from the receipt. The
binding here is the execution check together with the paired
receipts. I independently used signed sample words divided by
`2^(17 + shift[k])`, evaluated the cubic at each retained
gap as an exact rational, and propagated through the archived
post-projection weights. No observed phase wrap changed a decoded
coefficient difference.
[Fixture and scale record](../../benchmarks/batch-097-interleaved-cubic-fixture.json)

## Independent measurements

| Gadget digits | Layout | Raw bank MiB | Worst decoded scalar error over both draws | Worst projected feature error over both draws |
| --- | --- | ---: | ---: | ---: |
| Two | Four at 1024 | 51.25 | `1.38304e−4` | `1.81057e−5` |
| Two | One at 4096 | 205 | `7.92882e−4` | `4.49290e−4` |
| Three | Four at 1024 | 76.875 | `9.00914e−6` | `1.27036e−5` |
| Three | One at 4096 | 307.5 | `8.30439e−5` | `1.95099e−5` |

The worst sampled normalized torus coefficient errors at three
digits are `4.38310e−8` and `3.95930e−8` across the two
small-ring draws, both below the sufficient `6.57032e−8`
target. The larger ring exceeds that target in both draws. Its
decoded scalar error also exceeds the feature margin after the
frozen maximum sensitivity in the first draw. The address
exception is probe `model:478:375:2` at exact gap
`−68629889901/274877906944`. The nominal coarse exponent
is −8. Draw one selects exponent −18 and bin −3, while
the declared window permits bins −2 through 0. This is the same
input in all four arms. Observed accuracy on that input
supplies no general enlargement of the approximation envelope.

The paired median CPU ratios for degree 1024 divided by degree
4096 are `0.896251` and `0.900924` across the two draws at
two digits, and `0.897151` and `0.899965` at three.
The paired wall ratios are within `0.0002` of those CPU
ratios. Timed operations are public coarse rounding, rotations,
and all four sample extractions. Keygen, bank serialization,
warmup, the phase checks, and clear recombination are outside
these spans. Recorded online allocation churn is zero in all arms.
The process runs unreserved, so the timing is diagnostic. Each
degree-1024 output mask has 1,024 words and each degree-4096
output mask has 4,096. Both layouts produce four masks per
head. The banks contain identical gadget row counts at a fixed
depth and their 40-byte serialized headers differ from the raw
coefficient footprint.

This experiment uses the known aligned multiple-output lookup
layout and gives a direct comparison with separate smaller
rotations on real model gaps. It tests a programmable lookup
component with an exact clear cubic and exact rational projection
in the analysis. The B095 stock odd control supplies
247,595,008 modeled gadget words after the gap. In the
corresponding proxy, eight heads of either B097 layout read
`8 × 4 × 820 × 4096 × digits` words. This is 86.82% of the
stock control at two digits and 130.23% at three. The index
rounding, four extractions, bridge banks and encrypted cubic
completion have separate costs. The full encrypted cubic
and both conversions remain outside the observed CPU and
precision boundaries.
[Multiple-output rotation](https://eprint.iacr.org/2024/323.pdf#page=12) ·
[Return obligations](../batches/096-torus-carry-return.md) ·
[Packed CKKS counterbaseline](../batches/095-factored-gap-control.md)

## Selected exact replay

This check retrieves the projected feature peak and address
exceptions directly from the archived signed phase words,
without the production replayer.

```sh
python3 - <<'PY'
from fractions import Fraction
import json
from pathlib import Path

base = 'benchmarks/batch-097-interleaved-cubic'
fixture = json.loads(Path(base + '-fixture.json').read_bytes())
receipt = json.loads(Path(base + '-raw.json').read_bytes())
for arm in receipt['arms']:
    values = {}
    exceptions = []
    for probe, o in zip(fixture['probes'], arm['observations'], strict=True):
        label, word = probe['label'], probe['gap_word']
        assert label == o['label']
        gap = Fraction(word, 2**40)
        j = o['coarse_address'] // 8
        assert o['table_words'] == fixture['table'][j + 77]
        if not (gap - Fraction(1, 4)) // Fraction(1, 4) <= j <= (gap + Fraction(1, 4)) // Fraction(1, 4):
            exceptions.append(label)
        values[label] = sum(Fraction(phase, 1 << (17 + shift)) * gap**k
                            for k, (phase, shift) in enumerate(zip(o['sample_phases'], fixture['torus_shifts'], strict=True)))
    peak = Fraction(0)
    for pair in fixture['model_pairs']:
        errors = [values[label] - Fraction(target) for label, target in zip(pair['probes'], pair['target'], strict=True)]
        for column in zip(*pair['head_weights'], strict=True):
            peak = max(peak, abs(sum(Fraction(weight) * e for weight, e in zip(column, errors, strict=True))))
    assert peak < Fraction(1, 2000)
    assert exceptions == ([] if arm['draw'] == 0 else ['model:478:375:2'])
    print(arm['draw'], arm['degree'], arm['digits'], float(peak), exceptions)
PY
```
