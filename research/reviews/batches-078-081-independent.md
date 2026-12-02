# Batches 078, 080 and 081 independent review

## Prefix controls and square-prime calculation

Batch 078 holds `Q`, the factor-64 circuit and the raw ciphertext fixed
within each one-P and two-P pair. The source draws one secret for each
block and issues a separate bank for each special basis. The input hash
and size match within all sixteen pairs. Both variants qualify zero of
sixteen. Each has fourteen first failures at attention normalization and
two at FFN normalization. The two-P bank contains 1,245,752,934 bytes
versus 2,296,463,910 for one P. That storage result applies to an
unqualified prefix. [Batch 078](../batches/078-normalization-key-switch-basis.md) ·
[Paired raw observations](../../benchmarks/batch-078-first-layer-prefix.json)

After squaring and rescaling, the encoded scale is `S²/q`. The six
rotations and additions preserve that scale while summing each
64-feature period. Retagging by `64*radius` represents the mean square
divided by the radius, and adding `(epsilon−center)/radius` gives the
fitted polynomial coordinate. The target removed prime for argument
scale `S=2^34` is therefore `S*64*radius`. The selected primes are the
nearest primes congruent to one modulo 65,536 to the exact decimal-radius
targets. I checked each by trial division and found a factor of every
closer admissible integer. The argument scales from the exact rational
calculation match the measured log scales.

| Square | Exact target | Old Q prime | Selected Q prime | Argument log scale, old / adjusted |
| --- | ---: | ---: | ---: | ---: |
| Attention, Q19 | 1,786,706,395,136 / 25 | 17,188,126,721 | 71,468,187,649 | 36.05589026 / 34.00000138 |
| FFN, Q12 | 2,199,023,255,552 / 25 | 17,185,570,817 | 87,961,108,481 | 36.35566509 / 33.99999708 |

Batch 080 retains the one-P factor-64 circuit and changes only those
two entries in the Q list. The first seven Q primes remain unchanged.
The comparison uses the same clear tokens, fits, stages and gate as
Batch 078, with independent encryptions and keys on the adjusted Q.
The new Q product adds 4.41156 bits. Counts in native serialized bytes
stay fixed because both square primes occupy one 64-bit limb. The
comparison associates the precision improvement with this modulus
profile. Individual error sources and joint security remain separate.
[Batch 080](../batches/080-normalizer-square-primes.md) ·
[Raw adjusted-prefix observations](../../benchmarks/batch-080-first-layer-prefix.json)

I checked every saved stage of the sixteen adjusted-prefix samples.
All pass `5e-4` at all 16,384 physical slots. The largest recorded
absolute error is `2.114e-5` at the second energy coordinate. The
normalized FFN handoff remains at level six with log scale 34 and its
declared gain of 64 on the semantic coordinate. The one-P bank matches
the old one-P bank byte for byte in size, and both use 251,658,240
prepared coefficient bytes. The two-P bank uses 268,435,456 prepared
coefficient bytes. Independent counts reconstruct the width-eight
attention cap union, per-key digit and limb counts, serialized headers
and every reported total.

## Encrypted first-layer qualification

Batch 081 applies the adjusted Q12 and Q19 in the full-layer runner.
The source computes each predecessor from the raw input ciphertext,
then feeds that encrypted level-six state to the FFN. For each of eight
tokens, both arms share the raw ciphertext hash and all common prefix
keys. Each of the five prefix checkpoint maxima is identical within
each pair. The output is the encrypted FFN plus the carried residual,
at level zero and scale `2^34` with the ordinary 256-slot tag. Both
arms pass all seven physical checkpoint gates. The largest FFN
deviation is `4.828e-4` in the diagonal arm, close to the `5e-4` gate.
This is one secret-key draw over eight fixed token inputs per arm.
[Batch 081](../batches/081-composed-layer-qualification.md) ·
[Qualification receipt](../../benchmarks/batch-081-first-layer-qualification.json)

| Arm | Full-physical final max error | 256-tag release max error | Aggregate model-relative error | Worst model-relative error | Serialized key bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Diagonal | 4.8196e−4 | 6.4682e−5 | 0.57401% | 3.94080% | 2,326,874,942 |
| Odd stride | 3.6069e−4 | 3.5711e−4 | 0.57394% | 3.94464% | 2,377,210,558 |

Original-model energy sums agree with the pinned public fixture, and
the reported original-model residual sums reproduce the table. Both
arms send 10,486,382 bytes and return 524,606. The odd-stride bank
adds 50,335,616 bytes under the historical B075 down layouts. This
agrees with the cap-aware predictor because the predecessor already
covers the high-cost W1 rotations in both layouts. The fixed predecessor
bank leaves only 30,411,032 serialized bytes, or 1.307%, that a suffix-only
change could remove from the diagonal bank. The isolated W2 quotient in
Batch 079 is a separate comparison with a strengthened ordinary control.
Batch 081 includes checkpoint decoding and comparison in the recorded
intervals. Deployment timing remains open. [Cap and phase evidence](../../benchmarks/batch-081-first-layer-replay.json) ·
[Qualification process](../../benchmarks/batch-081-first-layer-qual-process.json) ·
[Batch 079 comparison](batch-079-independent.md)

## Independent reproduction

I ran the following checks on macOS 27.2.1 ARM64 with Python 3.12.10
against the archived observations and the pinned B074 composition
fixture. The receipts identify Go 1.25.2 for the encrypted executions.
This review replayed the published gates and arithmetic. [Fixture preparation](../batches/074-first-layer-refit.md) ·
[Independent fixture reconstruction](batches-074-075-independent.md)

~~~sh
python3 -m experiments.stories_first_layer_replay 081 --check-current-sources \
  | diff - benchmarks/batch-081-first-layer-replay.json
python3 - <<'PY'
from collections import Counter
from datetime import datetime
from fractions import Fraction
import hashlib, json, math
from pathlib import Path

def load(batch, kind):
    p = Path(f'benchmarks/batch-{batch}-first-layer-{kind}.json')
    raw = p.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()

a,_ = load('078', 'prefix')
b,_ = load('080', 'prefix')
c,cs = load('081', 'qualification')
process,_ = load('081', 'qual-process')
fixture = Path('.check/b075/composition-fixture.json').read_bytes()
f = json.loads(fixture)
assert a['fixture_sha256'] == b['fixture_sha256'] == c['fixture_sha256'] == hashlib.sha256(fixture).hexdigest()
assert a['q'] == b['baseline_q'] and a['q'][:7] == b['q'][:7] and b['q'] == c['q']
assert [i for i,(x,y) in enumerate(zip(a['q'],b['q'],strict=True)) if x!=y] == [12,19]
assert a['plans']['one_p']['p'] == b['p'] == c['p'] == [4503599627763713]
assert a['plans']['two_p']['p'] == [4503599627763713,4503599626321921]
assert a['factor'] == b['factor'] == c['normalization_scale_factor'] == 64
assert a['completed'] and b['completed'] and a['gate'] == b['gate'] == 5e-4
assert a['tokens'] == b['tokens'] == [1,304,340,0,64,128,256,511]

S, n = 2**34, 32768
def factor(q):
    return next((j for j in range(3,math.isqrt(q)+1,2) if q%j==0),None)

for i, k, radius in ((19,0,Fraction(13,200)), (12,3,Fraction(2,25))):
    target = S*64*radius
    prime = b['q'][i]
    gap = abs(prime-target)
    assert prime%(2*n) == 1 and factor(prime) is None
    lower, upper = [math.floor((target+side*gap-1)/(2*n)) for side in (-1,1)]
    near = [1+2*n*j for j in range(lower,upper+2) if abs(1+2*n*j-target)<=gap and 1+2*n*j!=prime]
    assert all(factor(q) for q in near)
    print(i, target, [(q,factor(q)) for q in near])
    assert abs(math.log2(S*target/prime)-b['expected_checkpoint_log_scales'][k]) < 1e-12

assert len(a['blocks']) == len(b['blocks']) == 2
seen_old, seen_new = set(),set()
for A,B in zip(a['blocks'], b['blocks'], strict=True):
    assert len(A['samples']) == 16 and len(B['samples']) == 8
    assert [s['token'] for s in B['samples']] == a['tokens']
    for token in a['tokens']:
        x,y = [s for s in A['samples'] if s['token']==token]
        assert x['basis']!=y['basis'] and x['input_sha256']==y['input_sha256']
        assert x['input_bytes']==y['input_bytes'] and x['execution_ok'] and y['execution_ok']
        assert not x['pass'] and not y['pass']
        seen_old.add(x['input_sha256'])
    for s in B['samples']:
        assert s['pass'] and s['execution_ok'] and len(s['checkpoints']) == 6
        assert [v['stage'] for v in s['checkpoints']] == b['checkpoint_order']
        assert [v['level'] for v in s['checkpoints']] == [18,13,12,11,6,6]
        for v, scale in zip(s['checkpoints'], b['expected_checkpoint_log_scales'], strict=True):
            assert v['pass'] and 0<=v['max_absolute_error']<=b['gate'] and v['physical_slots']==16384
            assert abs(v['log_scale']-scale) < 1e-9
        seen_new.add(s['input_sha256'])
    assert A['keys']['one_p']['keys'] == B['keys']
    assert A['keys']['one_p']['serialized_bytes'] == B['serialized_key_bytes']
assert len(seen_old)==len(seen_new)==16 and not seen_old.intersection(seen_new)
for basis in ('one_p','two_p'):
    failures=Counter(s['first_failure'] for block in a['blocks'] for s in block['samples'] if s['basis']==basis)
    assert failures == {'attention_normalized':14,'ffn_normalized':2}

key_sizes = {'one_p':2296463910,'two_p':1245752934}
def gadget(level,p):
    digits = (level+p)//p
    return 16+digits*(48+16*(level+1+p)*(n+1))

for block in a['blocks']:
    for name,bank in block['keys'].items():
        p = len(a['plans'][name]['p'])
        relin,*rots = bank['keys']
        assert relin['q_level']==19 and relin['serialized_bytes']==gadget(19,p)
        expected = {pow(5,j,2*n):13 for j in (*range(1,8), *range(8,64,8))}
        expected.update({pow(5,1<<j,2*n):18 for j in range(6)})
        assert {k['galois_element']:k['q_level'] for k in rots}==expected
        assert Counter(k['q_level'] for k in rots)=={13:8,18:6}
        assert all(k['serialized_bytes']==16+gadget(k['q_level'],p) for k in rots)
        assert all(k['rns_digits']==(k['q_level']+p)//p and k['p_level']==p-1 for k in bank['keys'])
        assert bank['serialized_bytes']==key_sizes[name]==6+gadget(19,p)+sum(24+gadget(q,p) for q in expected.values())
        assert a['plans'][name]['prepared_coefficient_bytes']==64*n*8*(14+p)
assert b['prepared_coefficient_bytes']==64*n*8*15

assert all(c[k]==process[k] for k in ('source_sha256','binary_sha256','execution_id','pid'))
assert c['completed'] and c['mode']=='qualification' and process['exit_code']==0 and process['artifact_sha256']==cs
assert not process['reservation']
t=[datetime.fromisoformat(s) for s in (process['launch']['time'],c['started_utc'],c['ended_utc'],process['finish']['time'])]
assert t==sorted(t)
[block] = c['blocks']
assert block['order']==['diagonal','odd_stride'] and len(block['samples'])==16
assert [s['token'] for s in block['samples']]==[tok for tok in a['tokens'] for _ in (0,1)]
prefix = c['plans']['predecessor']['cap']
assert {int(k):l for k,l in prefix.items()}==expected
assert c['plans']['predecessor']['prepared_coefficient_bytes']==64*n*8*15
for diag,odd in zip(block['samples'][::2], block['samples'][1::2], strict=True):
    assert diag['arm']=='diagonal' and odd['arm']=='odd_stride' and diag['input_sha256']==odd['input_sha256']
    assert all(diag['stage_max_error'][k]==odd['stage_max_error'][k] for k in a['checkpoint_order'][:-1])
for arm, key_bytes, counts, prepared in (
    ('diagonal',2326874942,{18:6,13:8,1:9,0:2},234094592),
    ('odd_stride',2377210558,{18:6,13:8,1:23,0:8},103546880),
):
    samples = [s for s in block['samples'] if s['arm']==arm]
    plan = c['plans'][arm]
    caps = plan['union_cap']
    suffix = plan['suffix_cap']
    assert caps=={k:max(prefix.get(k,-1),suffix.get(k,-1)) for k in prefix.keys()|suffix.keys()}
    assert Counter(caps.values())==counts and plan['relin_level']==19
    assert plan['suffix_prepared_coefficient_bytes']==prepared
    assert key_bytes == 6+gadget(19,1)+sum(24+gadget(l,1) for l in caps.values())
    for s in samples:
        assert 0<=s['output_max_error']<=5e-4 and 0<=s['original_relative']<=.15
        assert set(s['stage_max_error'])==set(a['checkpoint_order'][:-1])|{'ffn','ffn_residual'}
        assert all(0<=e<=5e-4 for e in s['stage_max_error'].values())
        assert (s['output_level'],s['output_degree'],s['output_slots'],s['output_log_scale']) == (0,1,256,34)
        assert (s['evaluation_key_bytes'],s['request_bytes'],s['response_bytes']) == (key_bytes,10486382,524606)
        energy = math.fsum(x*x for x in f['original_layer'][s['token']])
        assert abs(energy-s['expected_energy']) < 2e-12
        relative = math.sqrt(s['squared_residual'])/max(math.sqrt(energy),2**-20)
        assert abs(relative-s['original_relative']) < 2e-12
    aggregate=math.sqrt(sum(s['squared_residual'] for s in samples)/sum(s['expected_energy'] for s in samples))
    assert 0 <= aggregate <= .05
    print(arm, aggregate, max(s['original_relative'] for s in samples), key_bytes)
assert 2326874942-key_sizes['one_p']==30411032
PY
~~~
