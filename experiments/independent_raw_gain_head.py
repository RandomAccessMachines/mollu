"""Independently recompute B169's decisive head from public F20 operands."""
import contextlib
from fractions import Fraction
import io
import json
from math import ceil, factorial, floor, sqrt
from pathlib import Path
import runpy

review_path = Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.StringIO()):
    model = runpy.run_path(str(review_path / "independent_attention_successor.py"))

head = 2
width = 8
kv_head = head // 2
features = 64
embedding = model['embed']
key_previous, key_current, query = [], [], []
for token in range(512):
    row = embedding[token * features:(token + 1) * features]
    _, normalized = model['v_and_z'](row)
    k = model['mat'](model['wk'], normalized)
    rotated_k = model['rope'](k)
    rotated_q = model['rope'](model['mat'](model['wq'], normalized))
    q_features = rotated_q[head * width:(head + 1) * width]
    key_previous.append([round(v * (1 << 20)) for v in k[kv_head * width:(kv_head + 1) * width]])
    key_current.append([round(v * (1 << 20)) for v in rotated_k[kv_head * width:(kv_head + 1) * width]])
    query.append([round(v * (1 << 20) / sqrt(width)) for v in q_features])


def raw(previous, current):
    return sum(x * (a - b) for x, a, b in zip(query[current], key_previous[previous], key_current[current], strict=True))


benchmarks = review_path.parent / "benchmarks"
packet = json.loads((benchmarks / "batch-154-projection-fixture.json").read_bytes())
for row in [packet['warmup'], *packet['pairs']]:
    assert raw(*row['tokens']) == row['new_gap_f40'][head]

result = benchmarks / "batch-169-raw-bgv-gain.json"
archive = json.loads(result.read_bytes())
sealed = archive['full_waveform']['heads'][head]
words = {raw(i, j) for i in range(512) for j in range(512)}
assert len(words) == sealed['distinct']
assert [min(words), max(words)] == sealed['range']
for cutoff in range(1, 19):
    observed = sealed['distinct_tail_counts'][str(cutoff)]
    assert sum(m <= -(cutoff << 40) for m in words) == observed['negative']
    assert sum(m >= cutoff << 40 for m in words) == observed['positive']

cutoff, scale = 10, 1 << 17
epsilon = Fraction(9, 100000)
exp_lower = sum(Fraction(cutoff**i, factorial(i)) for i in range(81))
low = ceil(scale * (Fraction(1, 2) - 1 / (1 + exp_lower) - epsilon))
high = floor(scale * (Fraction(1, 2) + epsilon))
tail = sealed['distinct_tail_counts'][str(cutoff)]['negative']
degree = ceil(Fraction(tail, high - low + 1))
assert (tail, high-low+1, degree, (degree-1).bit_length()) == (25048, 29, 864, 10)
print('B169 independent head 2: all 33 frozen words and 36 tail counts match')
print(f'{len(words)} distinct words, negative cutoff {cutoff}: {tail} inputs, {high-low+1} codes, degree ≥ {degree}')
