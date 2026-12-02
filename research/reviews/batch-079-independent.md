# Batch 079 independent review

## Addressing and scope

I checked the frozen `quotient_destination` type against the compiled
Lean declaration. It proves that the destination has the required
feature residue and that its positive rotation returns the designated
source. It uses `d ∣ n` and the signed integer remainder. The only
reported axioms are `propext` and `Quot.sound`. The targeted Lean
check covered the wrap from source 0 to destination 16,383 for
feature 63 and a second example with signed source −1. Slot-orbit
positivity, support and injectivity are conditions of the Go layout.
Its bit masks implement the frozen remainders for positive power-of-two
period and orbit length. [Frozen target](../batches/079-output-residue-quotient.md) ·
[Lean theorem](../../Mollu/QuotientDestination.lean)

If two edges occupy the same diagonal and lane, the addressing
equalities recover the same source and output feature. Distinct
anchors identify distinct hidden units, and feature IDs are canonical
residues in `0..d-1`. For fixed feature residue `k`, the grid
`(j, δ)` with `0 ≤ j < n/d` and `0 ≤ δ < d` visits each source once
by `(k + d*j + δ) mod n`. Every anchor contributes its corresponding
matrix weight, and other lanes have zero mask. The final residue sum
therefore gives the dense weighted result. Coprimality of the row
stride with the period is unnecessary for this construction because
the masks explicitly choose the destination residue. The Lean theorem
has scalar addressing scope. The grid argument and the following
executions supply separate evidence for the realized map.
[Go implementation](../../experiments/quantized/stories_quotient_down_test.go)

An independent integer replay used all 11,008 nonzero checkpoint W2
weights on a common binary denominator. It checked all 64 diagonals,
all destination collisions, and two distinct off-anchor inputs.
The ordinary `(256,1)`, striped `(8192,32)` and `(8192,33)`, and
target-ring striped `(16384,33)` slot and stride pairs have 2,016, 94,
93 and 93 wrapped products respectively. Every output slot agreed
exactly with the independent dense integer calculation in each case.

## Encrypted qualification and comparison

The target-ring receipt passed all 32 full-physical-slot comparisons.
Each arm tested the same four fixed hidden rows at two secret-key draws.
Each hidden row starts from a fresh encryption of the pinned clear
complex-step activation with deterministic nonzero values in unused
lanes. The server runs the actual W2 projection, real extraction and
collapse. This qualifies that stage at the seven-prime prefix. Earlier
normalization and FFN activation are outside the encrypted boundary.
[Qualification receipt](../../benchmarks/batch-079-output-residue-quotient.json)

| Arm | Diagonals | Galois caps at levels 1 / 0 | Serialized key bytes | Prepared coefficient bytes | Maximum complex error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary stock | 127 | 23 / 2 | 74,454,478 | 99,876,864 | 1.0211e−5 |
| Ordinary quotient | 64 | 15 / 2 | 49,286,798 | 50,331,648 | 1.1608e−5 |
| Stride 32 quotient | 64 | 15 / 8 | 55,578,974 | 50,331,648 | 9.1932e−5 |
| Stride 33 quotient | 64 | 15 / 8 | 55,578,974 | 50,331,648 | 8.2064e−5 |

I independently reconstructed the pinned width-eight baby-step
giant-step rotations, conjugation and fold elements, and their
one-P serialized key sizes. The count reproduces every key and byte
entry in the receipt. Ordinary quotient cuts the isolated bank by
25,167,680 bytes and prepared coefficient storage by 49,545,216
bytes against ordinary stock. For whole-layer comparison the ordinary
control also receives the quotient. All three quotient arms then
have the same level-one rotation demand, which the higher-level
predecessor rotations can already satisfy. The striped forms retain
six additional level-zero fold keys compared with ordinary quotient.
The ordinary logical tag is 256 and the two striped tests retain
the full 16,384-slot tag. All three quotient cases produce period-64 output
values over the physical slots. A common integrated ciphertext
interface requires the corresponding metadata retag. The receipts
record storage and sampled accuracy. Runtime, process residency,
noise bounds and related-key security remain open for the comparison.
The implementation uses existing CKKS diagonal transforms and folding.
Novelty of the addressing composition remains provisional.

## Independent reproduction

The following checks use the Batch 054 fixture and the archived
Batch 079 receipt. I ran the exact arithmetic and receipt checks on
Darwin ARM64 with Python 3.12.10 and Lean 4.29.1.

~~~sh
source tools/lean-env.sh
LEAN_NUM_THREADS=1 lake env lean Mollu/QuotientDestination.lean
python3 - <<'PY'
import hashlib, json
from collections import Counter
from fractions import Fraction
from pathlib import Path

r = json.loads(Path('benchmarks/batch-079-output-residue-quotient.json').read_text())
raw = Path('.check/b054/encrypted-fixture.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == r['fixture_sha256']
w = [[Fraction(v) for v in row] for row in json.loads(raw)['w2']]
den = max(v.denominator for row in w for v in row)
assert all(den % v.denominator == 0 for row in w for v in row)
w = [[int(v*den) for v in row] for row in w]
d = len(w)
N = r['ring_degree']
assert r['schema'] == 'mollu/batch-079/output-residue-quotient/v1'
assert r['q'] == [140737488486401,17179672577,17180262401,17179410433,
                  17180393473,17181442049,17183014913] and r['p'] == [4503599627763713]
assert N == 32768 and r['completed'] and len(r['samples']) == 32
pairs = {(s['block'], s['row'], s['arm']) for s in r['samples']}
assert pairs == {(b,j,a['name']) for b in range(2) for j in (0,256,340,511) for a in r['arms']}

for n, stride in ((256,1), (8192,32), (8192,33), (16384,33)):
    h = len(w[0])
    xa, xb = [17*(s+1) for s in range(n)], [-23*(s+3) for s in range(n)]
    for j in range(h):
        xa[stride*j] = xb[stride*j] = 1+j*(-1+j%3)
    masks, wraps = {}, 0
    for k, row in enumerate(w):
        for j, weight in enumerate(row):
            if weight:
                s = j*stride
                shift = (s-k) % d
                t = (s-shift) % n
                assert (shift,t) not in masks and t%d == k and (t+shift)%n == s
                masks[shift,t] = weight
                wraps += s < shift
    assert len(masks) == 11008 and {b for b,_ in masks} == set(range(d))
    target = [sum(a*xa[j*stride] for j,a in enumerate(row)) for row in w]
    for x in (xa, xb):
        y = [0]*n
        for (shift,t), a in masks.items():
            y[t] += a*x[(t+shift)%n]
        for j in range((n//d).bit_length()-1):
            y = [v+y[(t+(d<<j))%n] for t,v in enumerate(y)]
        assert y == target*(n//d)
    print(n, stride, wraps)

gadget = lambda l: 16+(l+1)*(48+16*(l+2)*(N+1))
for a in r['arms']:
    n, name = a['output_slots'], a['name']
    shifts = ({(j-k)%n for j in range(d) for k in range(d)}
              if name == 'ordinary_stock' else set(range(d)))
    # The pinned ratio-one BSGS selects the first width with equal
    # counts, or the preceding width if the baby count overtakes.
    width = 1
    while len({b%width for b in shifts}) < len({b//width for b in shifts}):
        width *= 2
    if len({b%width for b in shifts}) > len({b//width for b in shifts}):
        width //= 2
    assert width == 8
    stages = [{b//width*width for b in shifts}, {b%width for b in shifts}]
    caps = {pow(5,b,2*N): 1 for b in set.union(*stages) if b}
    caps[2*N-1] = 1
    for j in range((n//d).bit_length()-1):
        caps[pow(5,d<<j,2*N)] = 0
    assert caps == {int(g):l for g,l in a['galois_caps'].items()}
    assert a['diagonals'] == len(shifts)
    assert a['prepared_coefficient_bytes'] == 24*N*len(shifts)
    assert a['evaluation_key_bytes'] == 6+sum(24+gadget(l) for l in caps.values())
    errors = [s['max_complex_error'] for s in r['samples'] if s['arm']==name]
    assert len(errors)==8 and all(0<=e<=5e-4 for e in errors)
    print(name, Counter(caps.values()), max(errors))
PY
~~~

## Companion Batch 077 terminal lookup

I audited the bounds against the actual 32,768-word table. The error
convolution bound `E*L` is `542,974,666`. For `T=2M+1` and
`S=2*E*L+1`, the two strict modulus bounds agree algebraically.
With the native `T=11,057`, I independently reproduced strict
lower bounds `12,007,341,774,956` for BGV and `11,981,278,990,988`
for CKKS. The signed convolution witness wraps once at the smaller
prime and recovers `2090` for the intended `−5516` under the native
BGV modulus. The pinned sampler rounds magnitudes bounded by 19.2
to at most 19. The pinned unbatched decoder's `[]uint64` path uses
the full coefficient buffer at level zero. The result concerns the
specific bounded-error decoder and serialized tests.
[Batch 077](../batches/077-terminal-first-layer-table.md) ·
[Pinned sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go#L157-L174) ·
[Pinned unbatched decoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L413-L519)

Multiplication by the client's query monomial is invertible. A
receiver who decrypts the whole translated table can recover all
entries, including the slots outside the named feature projection.
The raw request and response also expose mask components `a` and
`aW`. An observer with both can recover `W` when `a` is a unit in
the split prime ring. Public model weights are essential to this
release scope. An encrypted continuation has a separate cost. In
the actual named residue class 511 modulo 512, projection keeps
neither `X` nor `X^510` while retaining their product `X^511`.
