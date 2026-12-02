"""Exact finite-ring reference for Batch 019 (Conjugate-Invariant CKKS real subring)."""

import json


def neg_mul(f, g, q):
    n = len(f)
    out = [0] * n
    for i, fi in enumerate(f):
        for j, gj in enumerate(g):
            k = i + j
            if k < n:
                out[k] = (out[k] + fi * gj) % q
            else:
                out[k - n] = (out[k - n] - fi * gj) % q
    return out


def tau(f, q):
    n = len(f)
    return [f[0] % q] + [(-f[n - i]) % q for i in range(1, n)]


def galois(f, g, q):
    n = len(f)
    out = [0] * n
    for i, fi in enumerate(f):
        e = (i * g) % (2 * n)
        if e < n:
            out[e] = (out[e] + fi) % q
        else:
            out[e - n] = (out[e - n] - fi) % q
    return out


def mul_xh(f, q):
    n = len(f)
    h = n // 2
    out = [0] * n
    for i, fi in enumerate(f):
        e = (i + h) % (2 * n)
        if e < n:
            out[e] = (out[e] + fi) % q
        else:
            out[e - n] = (out[e - n] - fi) % q
    return out


def embed_ci(half_coeffs, q):
    h = len(half_coeffs)
    out = [0] * (2 * h)
    out[0] = half_coeffs[0] % q
    for i in range(1, h):
        out[i] = half_coeffs[i] % q
        out[2 * h - i] = (-half_coeffs[i]) % q
    return out


def run_reference():
    q = 65537
    inv2 = pow(2, -1, q)
    h = 8
    n = 2 * h

    f = embed_ci([5, 3, 7, 11, 13, 17, 19, 23], q)
    g = embed_ci([2, 29, 31, 37, 41, 43, 47, 53], q)

    assert tau(f, q) == f
    assert tau(g, q) == g
    assert f[h] == 0 and g[h] == 0

    fg = neg_mul(f, g, q)
    assert tau(fg, q) == fg
    assert fg[h] == 0

    galois_checks = {}
    for odd_g in range(1, 2 * n, 2):
        gf = galois(f, odd_g, q)
        assert tau(gf, q) == gf
        assert tau(galois(f, odd_g, q), q) == galois(tau(f, q), odd_g, q)
        galois_checks[str(odd_g)] = {"preserved_ci": True, "midpoint": gf[h]}

    # Two-real-to-one-complex packing: p = f + X^h * g
    xh_g = mul_xh(g, q)
    p = [(f[i] + xh_g[i]) % q for i in range(n)]
    tp = tau(p, q)
    rec_f = [((p[i] + tp[i]) * inv2) % q for i in range(n)]
    diff_p = [(p[i] - tp[i]) % q for i in range(n)]
    neg_xh_diff = [(-x) % q for x in mul_xh(diff_p, q)]
    rec_g = [(x * inv2) % q for x in neg_xh_diff]
    assert rec_f == f
    assert rec_g == g

    # Imaginary obstruction: w = X^h * g satisfies tau(w) = -w, w != 0, w + tau(w) = 0
    w = xh_g
    assert w != [0] * n
    assert tau(w, q) == [(-x) % q for x in w]
    assert tau(w, q) != w
    assert [(w[i] + tau(w, q)[i]) % q for i in range(n)] == [0] * n

    return {
        "batch": "019",
        "modulus": q,
        "ring_degree": n,
        "ci_dimension": h,
        "subring_closure_verified": True,
        "midpoint_vanishes": True,
        "odd_galois_elements_checked": len(galois_checks),
        "all_odd_galois_preserve_ci": True,
        "two_real_pack_exact_recovery": True,
        "imaginary_obstruction_verified": True,
        "sample_product_prefix": fg[:4],
        "sample_packed_prefix": p[:4],
    }


def main():
    print(json.dumps(run_reference(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
