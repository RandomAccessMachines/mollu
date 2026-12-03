"""Read-only finite reference for the B170 projection handoff, in ordinary binary64."""
from hashlib import sha256
import json
from math import cos, exp, fsum, pi, sin, sqrt
from pathlib import Path
from struct import unpack_from
from sys import argv

root = Path(__file__).resolve().parents[1]
if len(argv) != 2:
    raise SystemExit("provide the pinned Stories260K checkpoint path")
checkpoint = Path(argv[1])
paths = {name: root / 'benchmarks' / path for name, path in {
    'b089': 'batch-089-two-token-lut.json', 'b132': 'batch-132-terminal-packed-attention-fixture.json',
    'b154': 'batch-154-projection-fixture.json',
}.items()}
inputs = {name: json.loads(path.read_bytes()) for name, path in paths.items()}
bytes_ = checkpoint.read_bytes()
assert sha256(bytes_).hexdigest() == inputs['b132']['checkpoint_sha256'] == inputs['b154']['checkpoint_sha256']
n, hidden, layers, heads, kv_heads, words, context = unpack_from('<7i', bytes_)
assert (n, hidden, layers, heads, kv_heads, words, context) == (64, 172, 5, 8, 4, 512, 512)
width = n // heads
kv = width * kv_heads
weights = unpack_from(f'<{(len(bytes_)-28)//4}f', bytes_, 28)
offset = 0


def take(count):
    global offset
    old = offset
    offset += count
    return weights[old:offset]


embed, gamma_a = take(words * n), take(layers * n)[:n]
wq, wk, wv = (take(layers * rows * n)[:rows * n] for rows in (n, kv, kv))
wo, gamma_mlp = take(layers * n * n)[:n*n], take(layers * n)[:n]


def mat(w, x):
    length = len(x)
    return [fsum(w[j+k] * u for k, u in enumerate(x)) for j in range(0, len(w), length)]


def rope(x):
    y = []
    for i in range(0, len(x), 2):
        phase = 10000 ** (-(i % width) / width)
        a, b = x[i:i+2]
        y.extend((a*cos(phase)-b*sin(phase), a*sin(phase)+b*cos(phase)))
    return y


def v_and_z(x):
    inv = 1 / sqrt(1e-5 + fsum(e*e for e in x) / n)
    z = [e*g*inv for e, g in zip(x, gamma_a, strict=True)]
    return mat(wv, z), z


def cb(coeffs, x):
    before, term = 1.0, x
    parts = [coeffs[0]]
    for c in coeffs[1:]:
        parts.append(c*term)
        before, term = term, 2*x*term-before
    return fsum(parts)


def fit(lo, hi, degree):
    theta = [pi*(k+.5)/(degree+1) for k in range(degree+1)]
    mid, radius = (lo+hi)/2, (hi-lo)/2
    values = [1/sqrt(mid+radius*cos(t)) for t in theta]
    coeff = [fsum(v*cos(j*t) for t,v in zip(theta,values,strict=True))*2/(degree+1)
             for j in range(degree+1)]
    coeff[0] /= 2
    return lambda s: cb(coeff, (s-mid)/radius)


def guards(contrib, skip):
    sums = [fsum(c[f] for c in contrib) for f in range(n)]
    g = []
    for h in range(heads):
        pair = [complex(*[fsum((sums[f+k], skip[f+k],
                    *(-c[f+k] for c in contrib[:h]), *(c[(f+1)%(n//2)+k] for c in contrib[:h])))
                    for k in (0, n//2)]) for f in range(n//2)]
        for f, z in enumerate(pair):
            direct = complex(*[skip[f+k] + fsum(contrib[(h+j)%heads][(f+(h+j)//heads)%(n//2)+k]
                for j in range(heads)) for k in (0,n//2)])
            assert abs(direct-z) < 2e-15
        g.append(pair)
    return g


def check(row, f20):
    assert row['tokens'] == f20['tokens']
    previous, current = row['tokens']
    skip = embed[current*n:(current+1)*n]
    v0, z0 = v_and_z(embed[previous*n:(previous+1)*n])
    v1, z1 = v_and_z(skip)
    q1, k0, k1 = rope(mat(wq, z1)), mat(wk, z0), rope(mat(wk, z1))
    qrows, ideal, approx = [], [], []
    for h in range(heads):
        kvh = h // (heads // kv_heads)
        gap = fsum(q1[h*width+f]*(k0[kvh*width+f]-k1[kvh*width+f]) for f in range(width))/sqrt(width)
        gain = 1/(1+exp(-gap))
        soft = [gain*v0[kvh*width+f] + (1-gain)*v1[kvh*width+f] for f in range(width)]
        qrows.extend(soft)
        part = [fsum(wo[j*n+h*width+f]*soft[f] for f in range(width)) for j in range(n)]
        ideal.append(part)
        prof = inputs['b089']['selected_ckks']
        c = cb(prof['coefficients'][h], f20['new_gap_f40'][h] / (1<<40) / prof['radii'][h])
        approx.append([(u+v)/(2*(1<<13)) + c*(u-v)/(1<<13)
                       for u,v in zip(row['u'][h],row['v'][h], strict=True)])
    projected = mat(wo, qrows)
    truth = row['real_target']
    target_match = max(abs(a-b) for a,b in zip(projected,truth,strict=True))
    assert target_match < 5e-14
    ideal, approx = guards(ideal, skip), guards(approx, skip)
    def energy(group):
        return 1e-5 + fsum(z.real*z.real+z.imag*z.imag for z in group)/n
    s, a = [energy(g) for g in ideal], [energy(g) for g in approx]
    def norm(row, inv):
        return [complex(gamma_mlp[i]*z.real, gamma_mlp[i+n//2]*z.imag)*inv for i, z in enumerate(row)]

    ref, fitted = norm(ideal[0], 1/sqrt(s[0])), norm(approx[0], fitter(a[0]))
    def span(series):
        return [min(series), max(series)]

    e = 5e-4
    m = 2 * e * fsum(abs(v) for z in ideal[0] for v in (z.real,z.imag))/n + e*e
    lo = s[0]-m
    inverse = m / (2 * lo**1.5)
    envelope = max(max(abs(gamma_mlp[i])*(e/sqrt(lo)+abs(z.real)*inverse),
                      abs(gamma_mlp[i+n//2])*(e/sqrt(lo)+abs(z.imag)*inverse))
                   for i,z in enumerate(ideal[0]))
    return {'tokens': row['tokens'], 'archived_projection_max_component_discrepancy': target_match,
            'ideal_variance_h0': s[0], 'ideal_guards': span(s), 'P47_F13_variance_h0':a[0],
            'P47_F13_guards': span(a), 'prune_target_final_fitted_vs_model_component':
                max(max(abs(z.real-w.real), abs(z.imag-w.imag)) for z,w in zip(ref,fitted,strict=True)),
            'h0_projection_gate_only_finite_perturbation_bound': envelope}


fitter = fit(1/32, 1/4, 15)
source = [inputs['b132']['warmup'], *inputs['b132']['pairs']]
gapword = [inputs['b154']['warmup'], *inputs['b154']['pairs']]
rows = [check(r,g) for r,g in zip(source,gapword,strict=True)]
assert all(1/32 < r['P47_F13_guards'][0] <= r['P47_F13_guards'][1] < 1/4 for r in rows)
print(json.dumps({'reference': 'independent modeled B170 real Prune first-layer semantics and B154 approximation',
    'rows': rows, 'checkpoint_sha256': sha256(bytes_).hexdigest(),
    'archive_sha256': {n:sha256(p.read_bytes()).hexdigest() for n,p in paths.items()},
    'max_original_projection_discrepancy': max(r['archived_projection_max_component_discrepancy'] for r in rows),
    'h0': (min(r['ideal_variance_h0'] for r in rows), max(r['ideal_variance_h0'] for r in rows)),
    'ideal_all_groups': (min(r['ideal_guards'][0] for r in rows),max(r['ideal_guards'][1] for r in rows)),
    'P47_F13_all_groups': (min(r['P47_F13_guards'][0] for r in rows),max(r['P47_F13_guards'][1] for r in rows)),
    'max_fitted_vs_model': max(r['prune_target_final_fitted_vs_model_component'] for r in rows),
    'max_modeled_perturbation_h0':max(r['h0_projection_gate_only_finite_perturbation_bound'] for r in rows)},
    indent=2, allow_nan=False))
