# Batches 074 and 075 independent review

## Batch 074 public arithmetic and accuracy

The analytic degree-eight refit passed the frozen 5% aggregate and
15% per-row limits on 512 position-zero tokens and 256 previous
sequence holdout rows. The wider interval comes from the Batch 073
vocabulary screen. The new coefficients use only analytic Chebyshev
nodes. I computed the interpolation coefficients independently as
cosine sums and integrated the corresponding monomial polynomial.
The even remainder is `x·tanh(x/2)/2`. Keeping it even and restoring
`x/2` reproduces the exact parity used by the blocked degree-eight
circuit. The two degree-ten inverse RMSNorm approximations also match
independent cosine sums. [Frozen Batch 074](../batches/074-first-layer-refit.md)

| Numerical roster | Aggregate relative error | Worst relative error |
| --- | ---: | ---: |
| Position zero, new real gate | 0.42467% | 9.51196% |
| Position zero, new complex-step gate | 0.47037% | 10.49368% |
| Sequence holdout, new real gate | 0.99120% | 9.45852% |
| Sequence holdout, new complex-step gate | 1.06366% | 10.02205% |
| Fitted predecessor and isolated FFN | 0.47032% | 10.49343% |
| Fitted predecessor and residual-added first layer | 0.47515% | 4.06529% |

The worst position-zero complex-step token is 423. The worst sequence
complex-step row is 69 within the holdout, corresponding to original
fixture row 325. The signed normalized RMS energy ranges stay inside
`[-1,1]` for both fixed fits on the vocabulary. I reproduced the
fitted scalar and vector checkpoints, FFN, and layer fixture within
`2e-12` per value by evaluating the two attention matrix products
separately and applying normalization weights explicitly.

I also compiled the pinned binary32 C model and captured the same four
clear stages for all 512 position-zero tokens. The trace SHA-256 is
`204f2b26b4da0aef89ef53295818f9364de3af8f007a5376b8a53281e1668a8f`.
Against the independent binary64 model, its maximum coordinate
differences are `1.380e-6` for weighted attention RMSNorm, `5.043e-7`
for the attention residual, `5.631e-7` for weighted pre-FFN RMSNorm,
and `4.220e-6` for the FFN result. The C BOS input agrees exactly
with the recorded Batch 054 vector. Position zero has one active
value per head. The trace loop overwrites every key and value that
its reused model can read at that position. This is finite cleartext
accuracy for the declared rosters. Runtime, CKKS noise, security and
continuation beyond position zero require separate evidence.
[Pinned model](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c) ·
[Pinned checkpoint](https://huggingface.co/karpathy/tinyllamas/tree/cbffbc90324256436c13dc6b4592c82c1e716354/stories260K)

### Independent reproduction

Generate `.check/b074/refit.json` and `.check/b075/composition-fixture.json`
with the Batch 074 command and use the existing Batch 054 fixture.
I ran the following on Darwin ARM64 with Python 3.12.10, NumPy 2.3.5,
and Apple clang 21.0.0.

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 - <<'PY'
import hashlib, json, math, subprocess, tempfile
from pathlib import Path
from urllib.request import urlopen
import numpy as np
from numpy.polynomial import Polynomial as Poly
from experiments import capture_stories_ffn as c

checkpoint = Path('../prune-fhe/build/session-v2/assets/stories260K.bin')
fixture_path = Path('.check/b054/encrypted-fixture.json')
export_path = Path('.check/b075/composition-fixture.json')
receipt = json.loads(Path('.check/b074/refit.json').read_text())
raw = c.pinned(checkpoint.read_bytes(), c.CHECKPOINT_HASH, 'checkpoint')
fixture = json.loads(c.pinned(fixture_path.read_bytes(), '54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451', 'B054'))
export = json.loads(c.pinned(export_path.read_bytes(), receipt['composition_fixture_sha256'], 'B075'))
assert hashlib.sha256(Path('experiments/stories_first_layer_fit.py').read_bytes()).hexdigest() == receipt['source_sha256']

with urlopen(f'{c.SOURCE_ROOT}/run.c', timeout=10) as r:
    source = c.pinned(r.read(), c.SOURCE_HASH, 'C source').decode()
for marker, field in [('rmsnorm(s->xb, x, w->rms_att_weight + l*dim, dim);', 's->xb'),
                      ('// ffn rmsnorm', 'x'),
                      ('rmsnorm(s->xb, x, w->rms_ffn_weight + l*dim, dim);', 's->xb'),
                      ('matmul(s->xb, s->hb, w->w2 + l*dim*hidden_dim, hidden_dim, dim);', 's->xb')]:
    assert source.count(marker) == 1
    source = source.replace(marker, marker + f'\n        if (!l) fwrite({field}, sizeof(float), dim, trace);')
source = '#include <stdio.h>\nstatic FILE *trace;\n' + source
source += r'''
int main(int argc, char *argv[]) {
    if (argc!=3 || !(trace=fopen(argv[2], "wb"))) return 1;
    Transformer model;
    build_transformer(&model, argv[1]);
    for (int token=0; token<model.config.vocab_size; ++token) forward(&model, token, 0);
    free_transformer(&model);
    return fclose(trace);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp)
    (p/'run.c').write_text(source)
    subprocess.run(['clang', *c.C_FLAGS, str(p/'run.c'), '-o', str(p/'run'), '-lm'], check=True)
    subprocess.run([str(p/'run'), str(checkpoint.resolve()), str(p/'trace')], check=True)
    trace = (p/'trace').read_bytes()

raw_words = np.frombuffer(raw, '<f4', offset=28).astype(float)
width, hidden, layers, heads, kv_heads, vocab, _ = c.CONFIG
kv = kv_heads*(width//heads)
att = vocab*width
v0 = att + layers*(width + width*width + width*kv)
o0 = v0 + layers*kv*width
ffn = o0 + layers*width*width
w1, w2, w3 = [np.asarray(fixture[name]) for name in ('w1', 'w2', 'w3')]
emb = raw_words[:att].reshape(vocab, width)
gamma1, gamma2 = raw_words[att:att+width], raw_words[ffn:ffn+width]
v = raw_words[v0:v0+kv*width].reshape(kv, width)
o = raw_words[o0:o0+width*width].reshape(width, width)
assert np.array_equal(emb, export['raw'])
head_width = width//heads
indices = [(k//head_width//(heads//kv_heads))*head_width + k%head_width for k in range(width)]
def attention(x):
    values = (x*gamma1) @ v.T
    return (values[:, indices]) @ o.T

def coefficients(f, count):
    angles = [math.pi*(j+.5)/count for j in range(count)]
    values = [f(math.cos(a)) for a in angles]
    return [(1 if k==0 else 2)/count*math.fsum(y*math.cos(k*a) for y, a in zip(values, angles))
            for k in range(count)]

def monomial(c):
    x = Poly([0,1]); tm, tn = Poly([1]), x
    y = c[0]*tm + c[1]*tn
    for a in c[2:]:
        tm, tn = tn, 2*x*tn-tm
        y += a*tn
    return y

silu = lambda x: x/(1+np.exp(-x))
S, step = 5.5, 1/64
coef = [v if k%2==0 else (S/2 if k==1 else 0) for k,v in enumerate(
    coefficients(lambda z: S*z*math.tanh(S*z/2)/2, 9))]
assert max(abs(np.asarray(coef)-receipt['refit']['chebyshev'])) < 2e-14
P = monomial(coef); primitive = P.integ()
ref_integral = monomial(receipt['refit']['antiderivative'])
assert max(abs(ref_integral.coef-primitive.coef)) < 2e-13

def norm(x, i):
    en = np.einsum('ij,ij->i', x, x)/width + 1e-5
    if i is None:
        return x/np.sqrt(en)[:, None]
    lo, hi = [(0.03,0.16), (0.06,0.22)][i]
    midpoint, radius = (hi+lo)/2, (hi-lo)/2
    z = (en-midpoint)/radius
    cf = coefficients(lambda v: 1/math.sqrt(midpoint+v*radius), 11)
    assert max(abs(np.asarray(cf)-receipt['norms'][i]['chebyshev'])) < 2e-14
    assert np.max(np.abs(z)) <= 1
    return x*monomial(cf)(z)[:, None], z

def ffn(x):
    a, b = x@w1.T, x@w3.T
    return ((silu(a)*b)@w2.T, (P(a/S)*b)@w2.T, primitive(a/S+1j*step*b).imag/step@w2.T)

def gate(y, orig):
    delta = y-orig
    rows = np.linalg.norm(delta, axis=1)/np.maximum(2**-20, np.linalg.norm(orig, axis=1))
    return [float(np.linalg.norm(delta)/np.linalg.norm(orig)), float(max(rows)), int(np.argmax(rows))]

x1 = norm(emb, None)
a = emb + attention(x1)
x2 = norm(a, None)
true, real, complex_step = ffn(x2*gamma2)
c_trace = np.frombuffer(trace, '<f4').reshape(vocab, 4, width)
deltas = np.max(np.abs(c_trace - np.stack((x1*gamma1, a, x2*gamma2, true), axis=1)), axis=(0,2))
assert max(deltas) < 2e-5
assert np.array_equal(c_trace[1,2], fixture['inputs'][0])
tokens = [gate(y,true) for y in (real,complex_step)]
ix = [i for i,x in enumerate(fixture['splits']) if x == 'held_out']
assert len(ix) == 256
true_held, real_held, complex_held = ffn(np.asarray(fixture['inputs'])[ix])
sequences = [gate(y,true_held) for y in (real_held,complex_held)]
f1, z1 = norm(emb, 0)
fres = emb + attention(f1)
f2, z2 = norm(fres, 1)
_, _, fout = ffn(f2*gamma2)
fields = {'attention_energy_coordinate':z1[:,None], 'attention_normalized':f1, 'attention_residual':fres,
          'ffn_energy_coordinate':z2[:,None], 'ffn_normalized':f2}
assert max(np.max(abs(v - export['prefix'][k])) for k,v in fields.items()) < 2e-12
assert np.max(abs(fout-export['fitted_ffn'])) < 2e-12
assert np.max(abs(fres+fout-export['fitted_layer'])) < 2e-12
assert np.max(abs(a+true-export['original_layer'])) < 2e-12
isolated, layer = gate(fout, true), gate(fres+fout, a+true)
for measured, table in ((tokens, receipt['rosters']['position_zero']), (sequences, receipt['rosters']['sequence_holdout'])):
    for observed, arm in zip(measured, ('refit_real', 'refit_complex_step')):
        ref = table[arm]
        assert abs(observed[0]-ref['aggregate_relative']) < 2e-12
        assert abs(observed[1]-ref['worst_relative']) < 2e-12 and observed[2]==ref['worst_token']
for name, observed in [('isolated_ffn', isolated), ('layer', layer)]:
    ref = receipt['composition'][name]
    assert abs(observed[0]-ref['aggregate_relative']) < 2e-12
    assert abs(observed[1]-ref['worst_relative']) < 2e-12 and observed[2]==ref['worst_token']
assert all(m[0] <= .05 and m[1] <= .15 for m in (*tokens, *sequences, isolated, layer))
print(json.dumps({'c_trace_sha256':hashlib.sha256(trace).hexdigest(), 'c_vs_binary64_max_abs':deltas.tolist(),
                  'tokens_real_and_step':tokens,'sequences_real_and_step':sequences,
                  'holdout_worst_original_row':ix[sequences[1][2]],
                  'fit_composed_isolated':isolated, 'fit_composed_layer':layer}, indent=2))
PY
~~~

## Batch 075 stock CKKS checkpoint qualification

Both arms failed the first BOS qualification pair. The first energy
coordinate agreed within `3.890e-6`. The next recorded stage,
`attention_normalized`, differed by `0.043814` in each arm. The gate
is `5e-4`. The order in which the runner reports violations can vary
because the check iterates a Go map of recorded stage errors. This
ordering does not identify the first numerical departure.

The fitted polynomial evaluated exactly on the observed energy
perturbation cannot explain the size of the first normalization error
by itself. For the BOS reference coordinate `z = -0.244902`, take
`r = |z| + 3.890e-6`. The monomial derivative coefficient envelope
`sum k*|a_k|*r^(k-1)` of the first inverse RMS polynomial is below
`1.462` on the complex disk of radius `r`. Holding the raw vector
fixed, its largest absolute coordinate is `0.782779`, which gives
an induced output bound below `4.46e-6`. The failed checkpoint
localizes the large deviation to the normalization path.

The diagonal and odd-stride deployed banks contain `2,326,874,942`
and `2,377,210,558` serialized bytes. Independently reconstructing
each Galois element and the one-P gadget serialization reproduces
the byte counts exactly. The most expensive predecessor rotations
cover every diagonal W1 rotation, including the six rotations used
by the odd-stride W1. The B075 bank comparison therefore has a
different direction from B072's suffix-only comparison.

| Arm | Level 18 | Level 13 | Level 1 | Level 0 |
| --- | ---: | ---: | ---: | ---: |
| Diagonal | 6 | 8 | 9 | 2 |
| Odd stride | 6 | 8 | 23 | 8 |

Both arms have a common level-19 relin key. The public-cap union
retains a key for each Galois element at its maximum required cap.
The odd-stride bank adds `50,335,616` bytes, about `2.163%`. Crossing
the accuracy threshold stopped qualification before paired timing.
The failed profile supplies no paired runtime measurement.
[Qualification receipt](../../benchmarks/batch-075-first-layer-qualification.json) ·
[Process receipt](../../benchmarks/batch-075-first-layer-qual-process.json)

## Batch 076 scale transport and its boundary

Let the ordinary CKKS scale be `S`. Targeting `64*q` for the
inverse root and rescaling the product with the original `S`
vector by `q` yields scale `64*S` and the fitted normalized
value. The next attention map's plaintext scale is `q_att/64`,
so rescaling returns that exact-arithmetic output interpretation
to `S`. At the FFN boundary, retagging the fitted normalization
from `64*S` to `S` interprets its phase as 64 times the vector.
Dividing both public W1 and W3 by 64 cancels the change before
the FFN nonlinearity. The scale and coefficient changes leave
different rounding. The product scale before the normalization
rescale is near `2^74`, and remains well within the full combined
ciphertext modulus at the relevant levels for the slot magnitudes
in this fixture. This is a signal-scale headroom check. Sampler
noise and native polynomial rounding remain outside its scope.
[Frozen transport](../batches/076-scale-balanced-first-layer.md) ·
[Encrypted prefix](../../experiments/quantized/stories_first_layer_prefix_test.go)

The first BOS qualification pair rejected this precision transport.
Both arms miss the `5e-4` gate first at `attention_normalized`
with `8.402e-4`, then at `ffn_normalized` with `1.308e-2` before
the W1/W3 factor cancellation. The attention residual and the
second energy coordinate pass, with errors `7.651e-5` and
`1.011e-4` respectively. The second polynomial's value and derivative
envelopes on the complex perturbation disk are below `2.720` and
`0.805`. Evaluating the fitted polynomial and vector product exactly
while charging both observed input errors would keep the second
normalized vector within `3.00e-4`. The much larger observed error
therefore involves the backend normalization evaluation. Attribution
among the inverse evaluation, key operations and final rescale
remains open. B075 and B076 used their own realized keys across
campaigns, with pairwise sharing inside each run.

I checked both process receipts against source and executable digests,
process IDs, run identifiers, artifact digests and clock brackets.
Both completed a failed qualification for the same BOS token and
matched input within each diagonal and odd-stride pair. Bank counts
and wire bytes agree across the profiles. Both failed before eligible
timing. The claims here concern these recorded ciphertexts.
[Qualification receipt](../../benchmarks/batch-076-first-layer-qualification.json) ·
[Process receipt](../../benchmarks/batch-076-first-layer-qual-process.json)

~~~sh
python3 -m experiments.stories_first_layer_replay 075 --failure --check-current-sources \
  | diff - benchmarks/batch-075-first-layer-replay.json
python3 -m experiments.stories_first_layer_replay 076 --failure --check-current-sources \
  | diff - benchmarks/batch-076-first-layer-replay.json
~~~
