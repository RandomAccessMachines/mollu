"""Exact rational Newton schedules and decimal RMSNorm reference for Batch 023."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil
import platform


H = 8
EPS = F(1, 20)
D_MIN, D_MAX = F(7, 4), F(2)
MEAN_LIMIT = F(3, 20)
ALPHA = F(1, 2)
Z0, EXPLICIT0 = F(3, 2), F(5, 2)
INV0 = 2 / (D_MIN + D_MAX)
APPROX_LIMIT = F(1, 50000)
WAVE = [F(n, 100) for n in (45, -30, 60, -15, 25, -50, 35, -20)]
UPPER = [F(n, 10) for n in (6, -6, 4, -4, 4, 0, 0, 0)]
TINY = [F((-1) ** i, 100) for i in range(H)]
TINY_B = [-TINY[0], *TINY[1:]]


def mean_square(n):
    return sum(y*y for y in n) / len(n)


def root_iters(lo, hi, initial):
    x, y = lo * initial**2, hi * initial**2
    if not 0 < x <= y < 3:
        raise ValueError("initializer falls outside the positive Newton basin")

    def t_step(t):
        return t * (3 - t)**2 / 4

    lower = min(t_step(x), t_step(y))
    for k in range(1, 8):
        error = 3 * (1 - lower)
        if error <= APPROX_LIMIT:
            return k, error
        lower = t_step(lower)
    raise ValueError("iteration budget exhausted")


def root(s, y, times):
    for _ in range(times):
        y = y * (3 - s*y*y) / 2
    return y


def reciprocal(d):
    z = 1 - INV0*d
    return INV0 * (1 + z) * (1 + z*z) * (1 + z**4)


def decimal(f):
    return Decimal(f.numerator) / Decimal(f.denominator)


def normalized_oracle():
    slo, shi = EPS * D_MIN**4, 16*(MEAN_LIMIT + EPS)
    elo, ehi = EPS, EPS + 4 * MEAN_LIMIT / D_MIN**2
    iterations, p_bound = root_iters(slo, shi, ALPHA * Z0)
    explicit_iters, e_bound = root_iters(elo, ehi, EXPLICIT0)
    records = []
    with localcontext() as ctx:
        ctx.prec = 80
        for label, n1, n2, d1, d2 in [
            ("residual", WAVE, WAVE, F(9, 5), F(19, 10)),
            ("low", TINY, TINY_B, D_MIN, D_MIN),
            ("upper", UPPER, UPPER, D_MAX, D_MAX),
        ]:
            if not (D_MIN <= d1 <= D_MAX and D_MIN <= d2 <= D_MAX
                    and max(mean_square(n1), mean_square(n2)) <= MEAN_LIMIT):
                raise ValueError("fixture outside the public input contract")
            d = d1*d2
            pairs = list(zip(n1, n2, strict=True))
            n = [v*d2 + w*d1 for v, w in pairs]
            s = mean_square(n) + EPS*d*d
            ideal = [decimal(v) / decimal(s).sqrt() for v in n]
            normalized = [ALPHA*v*root(ALPHA**2*s, Z0, iterations) for v in n]
            folded = [v*root(s, ALPHA*Z0, iterations) for v in n]
            if normalized != folded:
                raise ValueError("finite Newton scaling identity failed")
            r1, r2 = reciprocal(d1), reciprocal(d2)
            x = [v*r1 + w*r2 for v, w in pairs]
            explicit = [v * root(mean_square(x) + EPS, EXPLICIT0, explicit_iters) for v in x]
            raw4 = [v*root(s, Z0, 4) for v in n]
            normalized4 = [ALPHA*v*root(ALPHA**2*s, Z0, 4) for v in n]
            err = lambda vals: max(abs(decimal(v)-w) for v, w in zip(vals, ideal, strict=True))
            models = {"normalized": normalized, "folded": folded, "explicit": explicit}
            if max(map(err, models.values())) > decimal(APPROX_LIMIT):
                raise ValueError("oracle exceeds approximation budget")
            fmt = lambda v: format(v, ".22e")
            records.append({
                "fixture": label, "n1": [float(v) for v in n1], "n2": [float(v) for v in n2],
                "d1": float(d1), "d2": float(d2), "ideal": [fmt(v) for v in ideal],
                "approximation": {k: [fmt(decimal(v)) for v in values] for k, values in models.items()},
                "approximation_max_error": {k: fmt(err(values)) for k, values in models.items()},
                "diagnostic_unretuned_four_error": fmt(err(raw4)),
                "diagnostic_normalized_four_error": fmt(err(normalized4)),
                "projective_s": str(s),
            })
        core = {
            "eps": float(EPS), "alpha": float(ALPHA), "normalized_initial": float(Z0),
            "explicit_initial": float(EXPLICIT0), "reciprocal_initial": float(INV0),
            "projective_iters": iterations, "explicit_iters": explicit_iters,
            "projective_s_interval": [str(slo), str(shi)], "explicit_s_interval": [str(elo), str(ehi)],
            "bound_units_per_slot": 10**12,
            "projective_scalar_bound_units": ceil(p_bound * 10**12),
            "explicit_root_only_bound_units": ceil(e_bound * 10**12),
            "fixtures": records,
        }
    return {"arithmetic": "exact Fraction recurrences; decimal reference at 80 digits",
            "python": platform.python_version(), "oracle": core,
            "oracle_sha256": sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}


if __name__ == "__main__":
    print(json.dumps(normalized_oracle(), indent=2, sort_keys=True, allow_nan=False))
