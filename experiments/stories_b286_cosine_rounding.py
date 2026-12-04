"""Attribute the B285 transparent cosine error with the stock scale geometry."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil, factorial, floor, isclose, isqrt, prod, sqrt
from pathlib import Path

from experiments import certified_precision as iv


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/286-cosine-rounding-spec.md"
RECEIPT = BENCH / "batch-286-cosine-rounding.json"
RAW_SHA = "7585ed7937a4a117931890d70ac6260b005f7aa02f95c2522c812262bcf10ff4"
INPUT_SHA = "6ca5cb4044d2e6a7a83107d5348d029f4aced11b52855b5fdab7b053959e9d57"
STOCK_SHA = "80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab"
PROFILE_SHA = "949d2f556be1d4b586478b54c9d76afc438f3bd19d36108b4cc42f9ac3519248"
N = 64
ROOTS = tuple(pow(5, i, 2*N) for i in range(N//2))
COEFFICIENT_GATE = F(1, 10_000)
TRANSPARENT_GATE = F(1, 100_000_000)


def pinned(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"unexpected source bytes for {path}")
    return json.loads(raw)


def between(lo, hi):
    return iv.interval(lo)[0], iv.interval(hi)[1]


def qmul(interval, scalar):
    lo, hi = sorted(F(x, iv.FIXED_UNIT)*scalar for x in interval)
    return between(lo, hi)


def nearest(x):
    return floor(x+F(1, 2)) if x >= 0 else ceil(x-F(1, 2))


def enclosed_round(lo, hi):
    r = nearest(lo)
    assert r == nearest(hi)
    margin = min(lo-(r-F(1, 2)), r+F(1, 2)-hi)
    assert margin > F(1, 2**80)
    return r, margin


def eighth_root(radicand):
    unit = 1 << 192
    lo = isqrt(isqrt(isqrt(radicand * unit**8)))
    return F(lo, unit), F(lo+1, unit)


def split_cheb(poly, degree):
    upper, lower = list(poly[degree:]), list(poly[:degree])
    for j in range(1, len(upper)):
        lower[degree-j] -= upper[j]
        upper[j] *= 2
    return upper, lower


def baby_coefficients(poly):
    upper, lower = split_cheb(poly, 16)
    return (*split_cheb(upper, 8), *split_cheb(lower, 8))


def scales(q, f):
    p = {0: F(1), 1: F(f)}
    for degree, level in ((2, 13), (4, 12), (8, 11), (16, 10)):
        p[degree] = p[degree//2]**2/q[level]
    p[3] = p[1]*p[2]/q[12]
    p[6] = p[3]**2/q[11]
    cosine = eighth_root(f*q[6]*q[7]**2*q[8]**4)
    m = (F(q[9]*q[10]*q[11])/(p[16]*p[8]), F(q[9]*q[10])/p[16], F(q[9]*q[10])/p[8], F(q[9]))
    return p, m, cosine


def quantize_babies(babies, power, accum, root):
    converted = []
    for coeffs, m in zip(babies, accum, strict=True):
        row = {}
        for j in range(0, len(coeffs), 2):
            a, b = sorted(t*coeffs[j]*m/power[j] for t in root)
            word, margin = enclosed_round(a, b)
            row[j] = {"integer": word, "nonzero_coefficient": bool(coeffs[j]),
                      "rounding_clearance_floor_in_2^-24": floor(margin*2**24)}
        converted.append(row)
    return converted


def cadd(a, b):
    return a[0]+b[0], a[1]+b[1]


def cmul(a, b):
    return a[0]*b[0]-a[1]*b[1], a[0]*b[1]+a[1]*b[0]


def cscale(a, s):
    return a[0]*s, a[1]*s


def csum(rows):
    return tuple(map(sum, zip(*rows)))


def norm2(a):
    return a[0]**2+a[1]**2


def midpoint(root):
    return (root[0]+root[1])/2


def parse_hex_scale(tag):
    mantissa, exponent = tag.removeprefix("0x").split("p")
    high, _, low = mantissa.partition(".")
    return F(int(high+low, 16), 16**len(low))*F(2)**int(exponent)


def coefficient_replay(poly, babies, integers, power, accum, root, observed):
    stages = {k: [tuple(map(F, z)) for z in v["values"]] for k, v in observed.items()}
    maxima = [F(0)] * 4
    terms = [dict.fromkeys(row, F(0)) for row in integers]
    ideal_error, rounded_error, rounded_error_lower = F(0), F(0), F(0)

    def difference(before_root_normalization, target):
        return [between(*sorted(x/t-y for t in root))
                for x, y in zip(before_root_normalization, target, strict=True)]

    for i, x in enumerate(stages["shift"]):
        ideal = [(F(1), F(0)), x]
        for _ in range(2, len(poly)):
            ideal.append(cadd(cscale(cmul(x, ideal[-1]), 2), cscale(ideal[-2], -1)))
        i8, i16 = ideal[8], ideal[16]
        check = (cmul(i8, i16), i16, i8, ideal[0])
        rebuilt = csum(cmul(w, csum(cscale(ideal[j], c) for j, c in enumerate(coeff)))
                       for w, coeff in zip(check, babies, strict=True))
        assert rebuilt == csum(cscale(t, c) for t, c in zip(ideal, poly, strict=True))
        powers = {0: ideal[0], 2: stages["T2"][i], 4: stages["T4"][i]}
        t3 = cadd(cscale(cmul(x, powers[2]), 2), cscale(x, -1))
        powers[6] = cadd(cscale(cmul(t3, t3), 2), (F(-1), F(0)))
        t8, t16 = stages["T8"][i], stages["T16"][i]
        weights = (cmul(t8, t16), t16, t8, ideal[0])
        unrounded, rounded = [], []
        for index, (coeff, multiplicity, a, w) in enumerate(zip(babies, integers, accum, weights, strict=True)):
            exact = cmul(w, csum(cscale(powers[j], coeff[j]) for j in multiplicity))
            quantized = cmul(w, csum(cscale(powers[j], entry["integer"]*power[j]/a)
                                      for j, entry in multiplicity.items()))
            maxima[index] = max(maxima[index], norm_upper2(difference(quantized, exact)))
            for j, entry in multiplicity.items():
                phase = cmul(w, powers[j])
                term_error = norm_upper2(difference(cscale(phase, entry["integer"]*power[j]/a),
                                                    cscale(phase, coeff[j])))
                terms[index][j] = max(terms[index][j], term_error)
            unrounded.append(exact)
            rounded.append(quantized)
        actual = stages["cosine"][i]
        ideal_error = max(ideal_error, norm2(cadd(csum(unrounded), cscale(actual, -1))))
        residual = difference(csum(rounded), actual)
        rounded_error = max(rounded_error, norm_upper2(residual))
        rounded_error_lower = max(rounded_error_lower, norm_lower2(residual))
    threshold2 = min(COEFFICIENT_GATE**2, ideal_error/100)
    if rounded_error <= threshold2:
        disposition = "accepted"
    elif rounded_error_lower > threshold2:
        disposition = "rejected"
    else:
        disposition = "inconclusive"
    return {"exact_factorization_reproduced": True,
            "unrounded_to_archive_max_complex_summary": sqrt(ideal_error),
            "rounded_to_archive_max_complex_summary": sqrt(rounded_error),
            "quantization_max_complex_by_baby_summary": list(map(sqrt, maxima)),
            "quantization_max_complex_by_term_summary": [{str(k): sqrt(v) for k, v in row.items()} for row in terms],
            "coefficient_rounding_gate": disposition}


def cosine_table():
    pi_lo, pi_hi = iv.pi_enclosure()
    pi = between(pi_lo, pi_hi)
    remainder = iv.interval(F(22, 7)**56/factorial(56))[1]
    values = []
    for k in range(2*N):
        x = qmul(pi, F(min(k, 2*N-k), N))
        xx = iv.mul(x, x)
        t = acc = iv.interval(1)
        for j in range(1, 28):
            t = iv.neg(iv.div_int(iv.mul(t, xx), 2*j*(2*j-1)))
            acc = iv.add(acc, t)
        values.append(iv.add(acc, (-remainder, remainder)))
    return values


def padd(a, b):
    return [x+y for x, y in zip(a, b, strict=True)]


def pscale(a, c):
    return [x*c for x in a]


def pconstant(x):
    return [x]+[0]*(N-1)


def pmul(a, b):
    out = [0]*N
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            if i+j < N:
                out[i+j] += x*y
            else:
                out[i+j-N] -= x*y
    return out


def embedding(coefficients, root_index, cos):
    def component(offset):
        out = iv.interval(0)
        for k, c in enumerate(coefficients):
            out = iv.add(out, qmul(cos[(k*root_index+offset)%(2*N)], c))
        return out
    return component(0), component(-N//2)


def decoded(values, scale, cos, slots):
    invert_scale = between(1/scale[1], 1/scale[0])
    return [tuple(iv.mul(u, invert_scale) for u in embedding(values, k, cos)) for k in ROOTS[:slots]]


def norm_upper2(real_imag):
    return sum(iv.magnitude(x)**2 for x in real_imag)


def norm_lower2(real_imag):
    distances = (max(0, low, -high) for low, high in real_imag)
    return F(sum(x*x for x in distances), iv.FIXED_UNIT**2)


def ring_replay(q, f, power_scales, babies, multipliers, accum, root, input_data, observed):
    cos = cosine_table()
    point_inputs = [F(p["input"]) for p in input_data]
    encoded = []
    for k in range(N):
        total = iv.interval(0)
        for r, z in zip(ROOTS, point_inputs):  # The remaining inputs are zero.
            total = iv.add(total, qmul(cos[(r*k)%(2*N)], z*F(f, N//2)))
        encoded.append(enclosed_round(*(F(v, iv.FIXED_UNIT) for v in total))[0])

    def bound(p, level):
        assert 2*max(map(abs, p)) < prod(q[:level+1])

    def down(p, level):
        bound(p, level)
        result = [(x+q[level]//2)//q[level] for x in p]
        bound(result, level-1)
        return result

    shifted = padd(encoded, pconstant(nearest(-F(f, 72))))
    powers = {0: pconstant(1), 1: shifted}
    for j, level in ((2, 13), (4, 12), (8, 11), (16, 10)):
        p = powers[j//2]
        raw = padd(pscale(pmul(p, p), 2), pconstant(nearest(-power_scales[j//2]**2)))
        powers[j] = down(raw, level)
    # T3 = 2 T1 T2 - T1, with scale alignment by the integer floor in Sub.
    t3 = down(padd(pscale(pmul(shifted, powers[2]), 2),
                   pscale(shifted, -floor(power_scales[2]))), 12)
    powers[6] = down(padd(pscale(pmul(t3, t3), 2), pconstant(nearest(-power_scales[3]**2))), 11)

    states = {}

    def check(stage, values, lo_hi, q_level):
        vals = decoded(values, lo_hi, cos, len(point_inputs))
        obs = observed[stage]["values"]
        assert observed[stage]["q_level"] == q_level
        archived_scale = parse_hex_scale(observed[stage]["scale_hex"])
        assert abs(archived_scale-midpoint(lo_hi)) < archived_scale*F(1, 2**110)
        errors = [norm_upper2(tuple(iv.sub(x, iv.interval(y)) for x, y in zip(z, ref, strict=True)))
                  for z, ref in zip(vals, obs, strict=True)]
        states[stage] = {"error_upper_summary": sqrt(max(errors)), "matches": max(errors) <= TRANSPARENT_GATE**2}

    check("input", encoded, (F(f), F(f)), 13)
    check("shift", shifted, (F(f), F(f)), 13)
    for j, level in ((2, 12), (4, 11), (8, 10), (16, 9)):
        check(f"T{j}", powers[j], (power_scales[j], power_scales[j]), level)

    products = []
    for row, level in zip(multipliers, (11, 10, 10, 9), strict=True):
        total = pconstant(0)
        for d, item in row.items():
            total = padd(total, pscale(powers[d], item["integer"]))
        bound(total, level)
        products.append(total)

    residues = {}

    def observed_drop(name, polynomial, level):
        result = down(polynomial, level)
        residues[name] = padd(result, pscale(polynomial, -F(1, q[level])))
        return result

    b0, b1, b2, b3 = products
    t8, t16 = powers[8], powers[16]
    g0 = padd(pmul(observed_drop("leading_baby_q11", b0, 11), t8), b1)
    hi = pmul(observed_drop("upper_giant_q10", g0, 10), t16)
    lo = padd(pmul(observed_drop("lower_baby_q10", b2, 10), t8), b3)
    final = observed_drop("final_q9", padd(hi, lo), 9)
    check("cosine", final, root, 8)

    propagated = {
        "leading_baby_q11": pscale(pmul(pmul(residues["leading_baby_q11"], t8), t16), F(1, q[10]*q[9])),
        "upper_giant_q10": pscale(pmul(residues["upper_giant_q10"], t16), F(1, q[9])),
        "lower_baby_q10": pscale(pmul(residues["lower_baby_q10"], t8), F(1, q[9])),
        "final_q9": residues["final_q9"],
    }
    mathematically_linear = pscale(padd(pmul(pscale(padd(pmul(pscale(b0, F(1, q[11])), t8), b1),
                                                      F(1, q[10])), t16),
                                       padd(pmul(pscale(b2, F(1, q[10])), t8), b3)), F(1, q[9]))
    assert padd(final, pscale(mathematically_linear, -1)) == [sum(c) for c in zip(*propagated.values())]
    normal8 = pscale(powers[8], 1/power_scales[8])
    normal16 = pscale(powers[16], 1/power_scales[16])
    weights = (pmul(normal8, normal16), normal16, normal8, pconstant(1))
    ideal_normalized = pconstant(0)
    multiplier_term = pconstant(0)
    for coeffs, multiplier, accumulator, weight in zip(babies, products, accum, weights, strict=True):
        ideal_baby = pconstant(0)
        for j in range(0, len(coeffs), 2):
            ideal_baby = padd(ideal_baby, pscale(powers[j], coeffs[j]/power_scales[j]))
        ideal_normalized = padd(ideal_normalized, pmul(ideal_baby, weight))
        multiplier_term = padd(multiplier_term, pmul(pscale(multiplier, 1/accumulator), weight))
    # Represent physical polynomials as a/T + b with exact rational vectors.
    # The scalar-only residual has a = multiplier_term, b = -ideal_normalized.
    # Each centered drop contributes its own integer-scaled vector to a.
    assert multiplier_term == mathematically_linear
    assert [sum(c) for c in zip(multiplier_term, *propagated.values())] == final

    ideal = decoded(ideal_normalized, (F(1), F(1)), cos, len(point_inputs))

    def fixed_power_error(numerator):
        rounded = decoded(numerator, root, cos, len(point_inputs))
        return sqrt(max(norm_upper2(tuple(iv.sub(x, y) for x, y in zip(a, b, strict=True)))
                        for a, b in zip(rounded, ideal, strict=True)))

    effects = {k: sqrt(max(map(norm_upper2, decoded(v, root, cos, len(point_inputs)))))
               for k, v in propagated.items()}
    return {"checkpoints": states, "all_match": all(x["matches"] for x in states.values()),
            "exact_rescale_decomposition": True, "rounding_effect_max_complex_summary": effects,
            "exact_joint_rounding_decomposition_on_reconstructed_powers": True,
            "coefficient_only_error_with_fixed_integer_powers_upper_summary": fixed_power_error(multiplier_term),
            "coefficient_plus_rescale_error_with_fixed_integer_powers_upper_summary": fixed_power_error(final),
            "scales_before_and_after_upper_giant_drop_summary": [
                float(midpoint(root)*accum[1]), float(midpoint(root)*accum[1]/q[10])],
            "initial_centered_coefficients": encoded, "cosine_centered_coefficients": final}


def replay(raw_path, input_path):
    raw = pinned(raw_path, RAW_SHA)
    inputs = pinned(input_path, INPUT_SHA)["points"]
    stock = pinned(BENCH/"batch-268-stock-refresh-screen-raw.json", STOCK_SHA)
    profile = pinned(BENCH/"batch-284-prime-scout.json", PROFILE_SHA)
    assert raw["source_revision"] == "f125330133d475321dc09d03d171676dd379b4db"
    assert raw["b282_cases_sha256"] == INPUT_SHA and raw["b284_sha256"] == PROFILE_SHA
    candidate = raw["candidate"]
    q, f = candidate["q"], candidate["input_scale"]
    assert (q, candidate["p"], f, candidate["output_scale"]) == (profile["selected_q"], profile["p"], profile["f"], profile["output"])
    assert candidate["transparent"]["transparent"] and len(inputs) == 20
    observed = candidate["transparent"]["stages"]
    assert all(len(stage["values"]) == len(inputs) for stage in observed.values())
    poly = list(map(F, stock["profiles"][47]["cos_exact_dyadic"][:29]))
    babies = baby_coefficients(poly)
    power, accum, root = scales(q, f)
    integers = quantize_babies(babies, power, accum, root)
    rounding = coefficient_replay(poly, babies, integers, power, accum, root, observed)
    phase = ring_replay(q, f, power, babies, integers, accum, root, inputs, observed)
    return {"schema": "mollu/b286-cosine-rounding/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b285_sha256": RAW_SHA, "b282_sha256": INPUT_SHA, "b284_sha256": PROFILE_SHA, "b268_sha256": STOCK_SHA,
            "integer_babies": [{str(k): v for k, v in row.items()} for row in integers],
            "coefficient_only": rounding, "transparent_subring": phase}


def matches_receipt(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(matches_receipt(v, expected[k]) for k, v in actual.items())
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(matches_receipt(a, b) for a, b in zip(actual, expected))
    if isinstance(actual, float):
        # Binary64 fields are descriptive summaries of exact intervals and decisions.
        return isclose(actual, expected, rel_tol=2e-15, abs_tol=0)
    return actual == expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, nargs="?", default=BENCH/"batch-285-scalar-trace-raw.json")
    parser.add_argument("inputs", type=Path, nargs="?", default=BENCH/"batch-282-fresh-scalar-raw.json")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    value = replay(args.raw, args.inputs)
    if args.verify and not matches_receipt(value, json.loads(RECEIPT.read_text())):
        raise ValueError("B286 receipt changed")
    print(json.dumps(value, indent=2, allow_nan=False))
