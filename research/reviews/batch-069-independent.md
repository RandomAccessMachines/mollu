# Batch 069 independent review

The compact repeated-slot schedule passes the frozen joint
criterion against the one-query E′ diagonal control. Its
paired median complete latency is 18.09% lower, with all
ten key blocks favorable. The provisioned evaluation-key
serialization is 41.85% smaller, with the same request and
reply lengths. The coefficient representations miss the
criterion against their matched slot controls. The finding
concerns an encrypted FFN with client-prepared input under
the measured CKKS parameters.
[Frozen schedule](../batches/069-fold-before-rescale.md) ·
[Qualification](../../benchmarks/batch-069-single-query-qualification.json) ·
[Timed receipt](../../benchmarks/batch-069-single-query-m1max.json)

## Source and precision

The four folded plans keep both projection products at
level six and scale 2^34 q₆. The compact plans conjugate
one product, add the other and fold the sum before its sole
projection rescale. The split plans fold their respective
products before rescaling each. Both reach level five at
2^34. The diagonal control retains its earlier schedule.
The current Go source preserves the sign conventions tested
by the Batch 067 exact oracle. Rescale movement preserves
the ideal arithmetic. The earlier failure and this
qualification used different cryptographic randomness, so
assigning the change in error to a specific rounding
source would require additional evidence.
[Projection code](../../experiments/quantized/stories_ffn_single_query_test.go) ·
[Exact orbit and sign checks](batch-067-independent.md#independent-exact-replay)

All five arms passed the first 16 calibration and 16 held-out
rows. The largest observed full-orbit projection residual was
about 1.6552e-6. The largest observed qualification output
residual was about 3.1102e-5. Across timed rows 272–291, the largest observed
absolute output error was 2.6963e-5, and worst-row error
was below 2.924% in every arm. The full-orbit probe decodes
with full dimensions, and each release checks all 256
declared logical words. These are sampled precision results.
The rank certificate concerns exact removal of the conjugate
term by a complex-linear factorization through 32 coordinates.
Encrypted runtime requires separate evidence.
[Exact rank review](batch-068-independent.md)

## Paired replay

The ten blocks use the prescribed order and disjoint warmups.
Each arm occurs twice at each order position. The timed
input pairs match one-to-one within those blocks. I verified
the per-sample timing partitions, output level, scale,
degree, logical slot count and error bounds. The 20 timing
samples group into ten keys. The ratios below are medians
over matched samples. Block counts use the median of each
block's two ratios.

| Contrast | Median ratio | Sample ratio range | Favorable blocks |
| --- | ---: | ---: | ---: |
| Split coefficients / split slots | 0.995493 | 0.987418–1.005775 | 9/10 |
| Compact coefficients / compact slots | 0.994295 | 0.966413–1.043026 | 8/10 |
| Compact slots / diagonal E′ | 0.819104 | 0.805655–0.854332 | 10/10 |
| Compact coefficients / diagonal E′ | 0.814954 | 0.805171–0.842733 | 10/10 |

The median complete times were 216.020 ms for E′, 334.832 ms
for split slots, 333.675 ms for split coefficients, 177.002 ms
for compact slots, and 175.855 ms for compact coefficients.
Relative to E′ the compact slot schedule reduces projection
time from 124.721 to 84.067 ms while performing nearly the
same nonlinear and down work. Relative to compact slots,
the coefficient variant's median encode time drops from
2.064 to 0.981 ms, and the median server portion remains
about 170.8 ms in both arms. Its key and wire sizes tie the
slot control and its paired gain falls below five percent.

I bound the retained source bundle and executable hashes to
both executions, the qualification hash to the timed receipt,
and the receipt hash, PID and run identity to the process
observer. The observer brackets the run, with 99 active
samples and a maximum gap of 0.569 s. Other system and app
activity appears in the samples. The paired run had no
cooperative reservation and supports a diagnostic timing
decision. These results treat the retained host peak of
1,862,549,504 bytes as whole-process memory.
[Source and observer replay](../../experiments/stories_ffn_single_query_replay.py) ·
[Process receipt](../../benchmarks/batch-069-single-query-process.json)

## Key caps and deployment interface

I reconstructed the Galois elements from the fixed weights,
powers of five and the pinned diagonal support split. Every
key identity and highest cap agrees with the manifests. The
split layouts raise six rotation keys to level six. Each compact
layout instead requires five level-six rotation keys and one
level-six conjugation key, reused at the lower output level.
Every arm also has level-five relinearization. The key totals
below include both lower caps and relinearization.

| Layout | Galois keys by cap | Modeled key coefficient bytes | Serialized key bytes |
| --- | --- | ---: | ---: |
| Diagonal E′ | 14 at 6, 9 at 1, 2 at 0 | 231,735,296 | 231,756,414 |
| Split pair | 6 at 6, 23 at 1 | 135,266,304 | 135,280,254 |
| Compact pair | 6 at 6, 22 at 1, 2 at 0 | 134,742,016 | 134,755,974 |

Every request uses 1,835,422 bytes and every reply uses
262,462 bytes. Public operands are prepared before the
request timer. The key material comparison uses actual
serialization and separates coefficient storage from
allocated and resident memory. The two compact layouts
use an identical key schedule and different client
encodings. Comparing the distinct diagonal and compact
key sets for joint security requires more than matching
the full ring and Q/P basis.

The input is one private normalized feature vector whose
client encodes in the layout prescribed by the arm. The
block computes both affine maps, the nonlinear gate and
encrypted real release. The request timer includes
encoding, encryption, in-process native serialization
and the full evaluation through release and extraction.
Passing an already-encrypted state between these layers,
restoring modulus budget, and network latency require
separate measurements. This measured improvement applies
to a schedule under established CKKS operations.

## Independent summary command

~~~sh
python3 - <<'PY'
from fractions import Fraction
from hashlib import sha256
from json import loads
from pathlib import Path
from statistics import median

where = Path('benchmarks')
raw = (where/'batch-069-single-query-m1max.json').read_bytes()
qual = (where/'batch-069-single-query-qualification.json').read_bytes()
q, t = loads(qual), loads(raw)
p = loads((where/'batch-069-single-query-process.json').read_bytes())
assert p['artifact_sha256'] == sha256(raw).hexdigest()
assert t['qualification_sha256'] == sha256(qual).hexdigest()
assert all(p[k] == t[k] for k in ('pid','execution_id','source_sha256','binary_sha256'))

for a,b in [('coefficient_trace','repeated_slots'),
            ('compact_coefficients','compact_slots'),
            ('compact_slots','diagonal'),
            ('compact_coefficients','diagonal')]:
    ratios, favor = [], 0
    for i,block in enumerate(t['blocks']):
        s = {(v['arm'], v['rows'][0]): v['complete_ns'] for v in block['samples']}
        assert block['inputs'] == [272 + 2*i,273 + 2*i]
        pairs = [Fraction(s[a,r],s[b,r]) for r in block['inputs']]
        ratios.extend(pairs)
        favor += median(pairs) < 1
        assert block['setup'][a]['key_bytes'] == q['qualification'][a]['key_bytes']
    print(a,b,float(median(ratios)),favor,q['qualification'][a]['key_bytes'])
PY
~~~
