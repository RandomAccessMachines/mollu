"""Independent exact checks for the projected subring return."""
from random import Random

BASE = 2303098641060364289
SPECIAL = 2305843009211662337
RAISE = 1099510054913
EARLY_TRACE_BASE = 2294654391711858689
CLASSES = (0, 1, 2)
SEED = 166093


def multiply(x, y):
    if len(x) != len(y):
        raise ValueError('degree mismatch')
    n = len(x)
    out = [0] * n
    for j, b in enumerate(y):
        if not b:
            continue
        for i, a in enumerate(x):
            if i + j < n:
                out[i + j] += a * b
            else:
                out[i + j - n] -= a * b
    return out


def projection(src):
    out = [0] * (len(src) // 4)
    for j in range(len(src) // 16):
        for g in CLASSES:
            out[4 * j + g] = src[16 * j + g]
    return out


def regroup(a, s):
    n = len(a) // 4
    masks, secrets = [], []
    for b in range(16):
        d = [0] * n
        sb = [0] * n
        for j in range(len(a) // 16):
            sb[4 * j] = s[16 * j + b]
            for g in CLASSES:
                r0 = a[16 * j + (g - b) % 16]
                i = 4 * j + g + (4 if g < b else 0)
                d[i % n] = -r0 if i >= n else r0
        masks.append(d)
        secrets.append(sb)
    return masks, secrets


def accumulate(xs):
    return list(map(sum, zip(*xs, strict=True)))


def centered(x, modulus):
    a = x % modulus
    return a - modulus if a > modulus // 2 else a


def sampled_phase_model(n, rng):
    radius = BASE // 2
    a = [rng.randint(-radius, radius) for _ in range(n)]
    body = [rng.randint(-radius, radius) for _ in range(n)]
    secret = [0] * n
    for i in rng.sample(range(n), 32):
        secret[i] = rng.choice((-1, 1))
    exact = projection(accumulate((body, multiply(a, secret))))
    masks, secrets = regroup(a, secret)
    partial = accumulate((projection(body), *[multiply(d, s) for d, s in zip(masks, secrets, strict=True)]))
    assert exact == partial
    carry = [(v - centered(v, BASE)) // BASE for v in partial]
    assert max(map(abs, carry)) <= 16
    return masks, secrets, projection(body), exact


def sampled_key_rows(rng):
    masks, secrets, body, exact = sampled_phase_model(64, rng)
    n = len(body)
    target = [rng.randrange(-1, 2) for _ in range(n)]
    q = BASE * RAISE
    qp = q * SPECIAL
    row_a, row_b, errors = [], [], []
    for sb in secrets:
        a = [rng.randrange(qp) for _ in range(n)]
        e = [rng.randint(-19, 19) for _ in range(n)]
        plain = [SPECIAL * j + k for j, k in zip(sb, e, strict=True)]
        b = [(p - z) % qp for p, z in zip(plain, multiply(a, target), strict=True)]
        row_a.append(a)
        row_b.append(b)
        errors.append(e)
    ac, bc = [accumulate([multiply(d, row) for d, row in zip(masks, data, strict=True)]) for data in (row_a, row_b)]
    e = accumulate([multiply(d, e) for d, e in zip(masks, errors, strict=True)])
    for x, z, r in zip(accumulate((bc, multiply(ac, target))), [v - b for v, b in zip(exact, body, strict=True)], e, strict=True):
        assert (x - SPECIAL * z - r) % qp == 0
    rho_a = [centered(v, SPECIAL) for v in ac]
    rho_b = [centered(v, SPECIAL) for v in bc]
    a_out = [(v - r) // SPECIAL for v, r in zip(ac, rho_a, strict=True)]
    b_out = [(v - r) // SPECIAL + b for v, r, b in zip(bc, rho_b, body, strict=True)]
    out = accumulate((b_out, multiply(a_out, target)))
    correction = accumulate((rho_b, multiply(rho_a, target)))
    assert all((SPECIAL * (y - z) - en + c) % qp == 0 for y, z, en, c in zip(out, exact, e, correction, strict=True))


def matrix_rank(mod, m):
    root = next(g for g in (pow(b, (mod - 1) // (2*m), mod) for b in range(2, 64)) if pow(g, m, mod) == mod - 1)
    tau = pow(root, 4, mod)
    inv = pow(tau, -1, mod)
    assert pow(root, 36, mod) != 1

    def shift(x):
        return [x[-1] * inv % mod] + x[:-1]

    columns = []
    for k in range(16):
        basis = [int(j == k) for j in range(16)]
        u = [basis[-b % 16] * (tau if b else 1) % mod for b in range(16)]
        candidate = [(x + root*y + root**2*z) % mod for x, y, z in zip(u, shift(u), shift(shift(u)), strict=True)]
        direct = [sum(pow(root, g, mod) * (tau if g < b else 1) * basis[(g-b)%16] for g in CLASSES) % mod for b in range(16)]
        assert candidate == direct
        columns.append(direct)
    for j in range(16):
        pivot = next(k for k in range(j, 16) if columns[k][j])
        columns[j], columns[pivot] = columns[pivot], columns[j]
        normalizer = pow(columns[j][j], -1, mod)
        columns[j] = [v * normalizer % mod for v in columns[j]]
        for k in range(j+1, 16):
            columns[k] = [(x - columns[k][j] * y) % mod for x, y in zip(columns[k], columns[j], strict=True)]
    return 16


def early_trace_support_witness():
    # A zero base phase can gain an off-subring integer carry after lifting.
    q, n = EARLY_TRACE_BASE, 128
    a = [(q-1)//2, (q-1)//2] + [0]*(n-2)
    secret = [int(j in {0, 1, *range(4, 124, 4)}) for j in range(n)]
    assert sum(secret) == 32
    product = multiply(a, secret)
    body = [-centered(coefficient, q) for coefficient in product]
    lifted = accumulate((product, body))
    assert not any(c % q for c in lifted) and lifted[1] == q
    assert lifted == [0, q] + [0]*(n-2)


def main():
    rng = Random(SEED)
    for n in (64, 128, 1024, 16384):
        for _ in range(3):
            sampled_phase_model(n, rng)
        print(f'N={n}, three all-coefficient signed projection cases verified')
    for _ in range(8):
        sampled_key_rows(rng)
    print('Eight exact QP row accumulation, signed rounding, and full phase correction cases verified')
    for modulus in (BASE, RAISE, SPECIAL):
        print(f'Primitive-root coefficient map rank modulo {modulus}: {matrix_rank(modulus, 4096)}')
    early_trace_support_witness()
    print('A centered lift of a zero base phase can have an off-subring carry')


if __name__ == '__main__':
    main()
