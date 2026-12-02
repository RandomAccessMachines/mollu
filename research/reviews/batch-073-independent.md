# Batch 073 independent review

The unchanged complex-step gate fails the per-token model-error
limit for token 340 at position zero. I reproduced this with the
pinned binary32 `llama2.c` forward evaluator and an independent
binary64 evaluation of the two frozen polynomials. Token 340 has
36.04% relative complex-step output error against the C reference,
above the 15% limit. The real degree-eight control also fails at
45.97%. This closes the tested full-vocabulary branch for both gates.
[Frozen contract](../batches/073-first-token-domain.md) ·
[All-token numerical receipt](../../benchmarks/batch-073-single-token-domain.json) ·
[Pinned C receipt](../../benchmarks/batch-073-single-token-c-reference.json)

The C program uses the same layer-zero hooks and compiler flags
as the archived capture. I called the position-zero forward
function directly for BOS and token 340 with fresh model state.
Independent binary32 accumulation reproduces all recorded W1, W3
and W2 coordinates bit for bit. The BOS FFN input equals the
archived Batch 054 vector exactly in this run. For token 340,
exact-form SiLU evaluated in binary64 agrees with the C output
within `2.76e-7` per coordinate. Its largest normalized gate
magnitude is 1.079048. Token 304 also exceeds the fitted interval
in the full-domain receipt and passes the per-row gate there.
The relative failure decision uses the measured output error,
with the interval excursion providing a diagnostic.
[Pinned source](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c) ·
[Pinned weights](https://huggingface.co/karpathy/tinyllamas/tree/cbffbc90324256436c13dc6b4592c82c1e716354/stories260K) ·
[Capture hooks](../../experiments/capture_stories_ffn.py)

| Token | Original C output L2 | Complex-step error L2 | Complex-step max absolute | Complex-step relative |
| --- | ---: | ---: | ---: | ---: |
| 1 (BOS) | 5.938391 | 0.031864 | 0.017151 | 0.536573% |
| 340 | 1.478370 | 0.532858 | 0.184207 | 36.043610% |

Token 340's real polynomial differs from binary64 SiLU by
0.679566 in output L2. The complex step changes that polynomial
output by 0.148089 in L2. In this fixture the real polynomial
already breaks the limit. These are cleartext results on public
embeddings with position-zero causal attention. The BOS result
preserves that narrower input for evaluating future composition.

## Targeted replay

Run from the repository root with the pinned B054 fixture and
the checkpoint available locally. The captured C trace had SHA-256
`467b69bb58414e72c95e5cc98f6b84586ea780691be68b7fa5f2c531d2e809f8`
on Darwin ARM64 with Apple clang 21.0.0.

~~~sh
python3 - <<'PY'
import json, math, os, struct, subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from experiments import capture_stories_ffn as c

checkpoint = Path(os.environ.get('MOLLU_STORIES_CHECKPOINT',
                      '../prune-fhe/build/session-v2/assets/stories260K.bin')).resolve()
payload, fields = c.layer_weights(c.pinned(checkpoint.read_bytes(), c.CHECKPOINT_HASH, 'checkpoint'))
weights = {n: struct.unpack_from(f'<{math.prod(f["shape"])}f', payload, 4*f['offset'])
           for n, f in fields.items()}
fixture = json.loads(c.pinned(Path('.check/b054/encrypted-fixture.json').read_bytes(),
    '54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451', 'fixture'))
with urlopen(f'{c.SOURCE_ROOT}/run.c', timeout=10) as response:
    source = c.pinned(response.read(), c.SOURCE_HASH, 'run.c').decode()
main = r'''
int main(int argc, char **argv) {
    if (argc != 3 || fegetround() != FE_TONEAREST) return EXIT_FAILURE;
    trace = fopen(argv[2], "wb");
    if (!trace) return EXIT_FAILURE;
    int tokens[] = {1, 340};
    for (int i = 0; i < 2; i++) {
        Transformer model;
        build_transformer(&model, argv[1]);
        forward(&model, tokens[i], 0);
        free_transformer(&model);
    }
    return fclose(trace);
}
'''
with TemporaryDirectory() as tmp:
    p = Path(tmp)
    (p/'run.c').write_text(c.instrument(source).decode().removesuffix(c.C_MAIN)+main)
    subprocess.run(['clang', *c.C_FLAGS, str(p/'run.c'), '-o', str(p/'run'), '-lm'], check=True)
    subprocess.run([str(p/'run'), str(checkpoint), str(p/'trace')], check=True)
    trace = (p/'trace').read_bytes()

def mv(w, x):
    d = len(x)
    return [math.fsum(a*b for a, b in zip(w[i:i+d], x, strict=True)) for i in range(0, len(w), d)]

def evaluate(coefficients, z):
    a, b = 1, z
    total = coefficients[0]+coefficients[1]*z
    for v in coefficients[2:]:
        a, b = b, 2*z*b-a
        total += v*b
    return total

print('trace', sha256(trace).hexdigest())
for token, row in zip((1, 340), struct.iter_unpack(f'<{c.TRACE_WIDTH}f', trace), strict=True):
    x, g_c, u_c, h_c, y_c = (row[v['offset']:v['offset']+v['width']] for v in c.FIELDS.values())
    for key, inp, out in (('w1', x, g_c), ('w3', x, u_c), ('w2', h_c, y_c)):
        c.verify_projection(weights[key], inp, out)
    g, u = mv(weights['w1'], x), mv(weights['w3'], x)
    z = [a/fixture['gate_scale'] for a in g]
    step = fixture['complex_step']
    exact = mv(weights['w2'], [a*b/(1+math.exp(-a)) for a, b in zip(g, u, strict=True)])
    real = mv(weights['w2'], [evaluate(fixture['chebyshev'], a)*b for a, b in zip(z, u, strict=True)])
    result = mv(weights['w2'], [evaluate(fixture['antiderivative'], complex(a, step*b)).imag/step
                                 for a, b in zip(z, u, strict=True)])
    err = [a-b for a, b in zip(result, y_c, strict=True)]
    relative = math.hypot(*err)/max(math.hypot(*y_c), 2**-20)
    assert max(abs(a-b) for a, b in zip(exact, y_c, strict=True)) < 1e-6
    assert (relative > 0.15) == (token == 340)
    if token == 1:
        assert max(abs(a-b) for a, b in zip(x, fixture['inputs'][0], strict=True)) < 1e-6
    print(token, max(map(abs, z)), math.hypot(*y_c), math.hypot(*err), max(map(abs, err)), relative,
          math.hypot(*(a-b for a, b in zip(real, exact, strict=True))),
          math.hypot(*(a-b for a, b in zip(result, real, strict=True))))
PY
~~~
