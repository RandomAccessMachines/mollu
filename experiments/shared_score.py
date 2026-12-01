"""Independent integer checks and evidence replay for the shared-score decision."""

import argparse
import json
import random
from fractions import Fraction
from pathlib import Path


def add(a, b):
    return [x + y for x, y in zip(a, b, strict=True)]


def neg(a):
    return [-x for x in a]


def mul(a, b):
    n = len(a)
    out = [0] * n
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            k = i + j
            out[k % n] += x * y if k < n else -x * y
    return out


def scale(a, c):
    return [c * x for x in a]


def rem(a, m):
    return [x % m for x in a]


def center(a, m):
    return [(x + m // 2) % m - m // 2 for x in a]


def phase(b, a, s):
    return add(b, mul(a, s))


def lower(a, p):
    numerators = add(a, neg(center(a, p)))
    assert all(x % p == 0 for x in numerators)
    return [x // p for x in numerators]


def residues(a, b, q):
    return rem(a, q) == rem(b, q)


def switch_fixture(rng, n, primes, p, secret, source, b, a, e):
    q = 1
    for qi in primes:
        q *= qi
    qp = q * p
    acc0, acc1, noise = scale(b, p), [0] * n, [0] * n
    for qi in primes:
        q_without = q // qi
        idempotent = q_without * pow(q_without, -1, qi)
        digit = center(a, qi)
        error = [rng.randint(-e, e) for _ in range(n)]
        mask = [rng.randrange(qp) for _ in range(n)]
        body = add(add(scale(source, p * idempotent), error), neg(mul(mask, secret)))
        acc0 = add(acc0, mul(digit, body))
        acc1 = add(acc1, mul(digit, mask))
        noise = add(noise, mul(digit, error))
    acc0, acc1 = rem(acc0, qp), rem(acc1, qp)
    remainder = phase(center(acc0, p), center(acc1, p), secret)
    residual_num = add(noise, neg(remainder))
    assert all(x % p == 0 for x in residual_num)
    residual = [x // p for x in residual_num]
    out = lower(acc0, p), lower(acc1, p)
    observed = phase(*out, secret)
    assert residues(observed, add(phase(b, a, source), residual), q)
    return out, residual


def integer_oracle():
    n, q0, delta, p, e = 8, 97, 113, 193, 2
    q = q0 * delta
    rng = random.Random(2026120214)
    for i in range(256):
        s, t = ([rng.randint(-1, 1) for _ in range(n)] for _ in range(2))
        x, y = ([rng.randint(-4, 4) for _ in range(n)] for _ in range(2))
        x, y = (add(z, [rng.randint(-e, e) for _ in range(n)]) for z in (x, y))
        xm, ym = ([rng.randrange(m) for _ in range(n)] for m in (q, q0))
        xb = add(x, neg(mul(xm, s)))
        sq0, sq1, sq2 = mul(xb, xb), scale(mul(xb, xm), 2), mul(xm, xm)
        pair, noise_s = switch_fixture(rng, n, (q0, delta), p, s, mul(s, s), [0] * n, sq2, e)
        relin0, relin1 = rem(add(sq0, pair[0]), q), rem(add(sq1, pair[1]), q)
        # Seeded random coefficients can hit either signed midpoint. Force both
        # midpoint behavior checks independently on every replay as well.
        assert center([delta // 2, delta // 2 + 1], delta) == [delta // 2, -(delta // 2)]
        assert center([p // 2, p // 2 + 1], p) == [p // 2, -(p // 2)]
        scaled = lower(relin0, delta), lower(relin1, delta)
        floor_residue = phase(center(relin0, delta), center(relin1, delta), s)
        numer = add(add(mul(x, x), noise_s), neg(floor_residue))
        assert all(z % delta == 0 for z in numer)
        assert residues(phase(*scaled, s), [z // delta for z in numer], q0)
        yt = add(y, neg(mul(ym, t)))
        switched, error_t = switch_fixture(rng, n, (q0,), p, s, t, yt, ym, e)
        assert residues(phase(*switched, s), add(y, error_t), q0)
        left = [add(scale(a, 2), b) for a, b in zip(scaled, switched, strict=True)]
        right = [add(a, scale(b, 2)) for a, b in zip(scaled, switched, strict=True)]
        direct = [add(a, neg(b)) for a, b in zip(scaled, switched, strict=True)]
        assert all(residues(add(a, neg(b)), c, q0) for a, b, c in zip(left, right, direct, strict=True))
    return {"seed": 2026120214, "degree": n, "q": [q0, delta], "p": [p], "trials": i + 1}


def bounded_values(terms, scale):
    center = 0
    radius = 0
    for term in terms:
        if term["index"] == 0:
            center += term["value"]
        else:
            radius += abs(term["value"])
    return Fraction(center - radius, scale), Fraction(center + radius, scale)


def replay(report):
    result = []
    for exp in report["experiments"]:
        n, (q0, d), (p,) = exp["degree"], exp["q"], exp["p"]
        rounding = Fraction(1 + n // 2, 2)
        input_error = Fraction(n * 20, d)
        relin = (rounding + Fraction((q0 + d - 2) * n * 20, 2 * p)) * n / d**2
        rescale = rounding * n / d
        switch = (rounding + Fraction((q0 - 1) * n * 20, 2 * p)) * n / d
        s = Fraction(2, 3) * input_error + input_error**2 + relin + rescale
        t = input_error + switch
        expected = {
            "input_slot_error": input_error,
            "square_key_switch_slot_error": relin,
            "square_rescale_slot_error": rescale,
            "second_input_switch_slot_error": switch,
            "square_total_slot_error": s,
            "second_total_slot_error": t,
            "shared_contrast_radius": s + t,
            "marginal_contrast_radius": 3 * (s + t),
        }
        for name, v in expected.items():
            assert Fraction(exp["analytic_bounds"][name]) == v
        x_l1_bound = Fraction(d, 3) + n * 20
        relin_coefficient = relin * d**2 / n
        head_at_square = x_l1_bound**2 + relin_coefficient
        head_at_scores = 2 * (head_at_square / d + rounding + d + 20 + switch * d / n)
        assert head_at_square == Fraction(exp["analytic_bounds"]["square_pre_rescale_coeff_limit"])
        assert head_at_scores == Fraction(exp["analytic_bounds"]["score_q0_coeff_limit"])
        assert 2 * head_at_square < q0 * d
        assert 2 * head_at_scores < q0
        cases = []
        for c in exp["cases"]:
            xlow, xhigh = bounded_values(c["x_integer_coefficients"], d)
            ylow, yhigh = bounded_values(c["y_integer_coefficients"], d)
            assert 0 < xlow <= xhigh < Fraction(1, 3)
            low, high = xlow**2 - yhigh, xhigh**2 - ylow
            assert float(low) - 1e-12 <= min(c["ideal_real_gap_range"])
            assert max(c["ideal_real_gap_range"]) <= float(high) + 1e-12
            assert c["shared_neg_abstain_pos"] == c["direct_neg_abstain_pos"]
            assert sum(c["shared_neg_abstain_pos"]) == n // 2
            assert sum(c["marginal_neg_abstain_pos"]) == n // 2
            cases.append({"id": c["id"], "ideal_gap_coefficient_interval": list(map(str, (low, high)))})
        result.append({"degree": n, "cases": cases})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = {"small_integer_model": integer_oracle()}
    if args.report is not None:
        result["recorded_fixture_replay"] = replay(json.loads(args.report.read_text()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
