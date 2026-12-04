"""Exact factor certificate and replay of the paired transparent stage values."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path

from stories_b278_short_scale import plan, pinned, STOCK_HASH, FIT_HASH


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
RAW = BENCH / "batch-289-factor-product-raw.json"
RECEIPT = BENCH / "batch-289-factor-product-replay.json"


def app_poly(coeffs, x):
    a, b = 1, x
    result = float(coeffs[0])
    for c in coeffs[1:]:
        result += float(c)*b
        a, b = b, 2*x*b-a
    return result


def horner(coeffs, x):
    y = 0
    for c in reversed(coeffs):
        y = y*x+float(c)
    return y


def max_error(a, b):
    return max(abs(x-y) for x, y in zip(a, b, strict=True))


def exact_hex(word):
    significand, exp = word.split("p")
    whole, _, fractional = significand.removeprefix("0x").partition(".")
    return F(int(whole+fractional, 16), 16**len(fractional))*F(2)**int(exp)


def coeff_product(a, b):
    product = [F(0)]*(len(a)+len(b)-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            product[i+j] += x*y/2
            product[abs(i-j)] += x*y/2
    return product


def derivative_bound(coefficients, radius):
    derivative = [j*c for j, c in enumerate(coefficients) if j]
    step = 2*radius/128
    bound = F(0)
    for i in range(128):
        x_lo = -radius+i*step
        x_hi = x_lo+step
        lo, hi = F(0), F(0)
        for c in reversed(derivative):
            corners = (lo*x_lo, lo*x_hi, hi*x_lo, hi*x_hi)
            lo, hi = min(corners)+c, max(corners)+c
        bound = max(bound, abs(lo), abs(hi))
    return bound


def compare(actual, expected):
    assert isclose(actual, expected, rel_tol=8e-10, abs_tol=8e-13), (actual, expected)


def stage_values(stage):
    result = [complex(r, j) for r, j in stage["values"]]
    assert len(result) == 20 and all(isfinite(z.real) and isfinite(z.imag) for z in result)
    return result


def replay(path):
    raw = path.read_bytes()
    report = json.loads(raw)
    assert report["schema"] == "mollu/b289-factor-product/v1" and report["status"] == "complete"
    assert report["source_revision"] == "fd0b331100820bf8698eb4c7dde3a7a609a6e1a4"
    spec = ROOT / "research/batches/289-factor-product-spec.md"
    assert sha256(spec.read_bytes()).hexdigest() == report["spec_sha256"]
    assert report["gate"] == 5e-4 and "fresh" not in report
    scout = pinned(BENCH/"batch-284-prime-scout.json", report["b284_sha256"])
    q, f = report["q"], report["input_scale"]
    assert (q, report["p"], f, report["output_scale"]) == (
        scout["selected_q"], scout["p"], 2**24, 2**33)
    candidate = pinned(BENCH/"batch-289-factor-candidate.json", report["candidate_sha256"])
    stock = pinned(BENCH/"batch-268-stock-refresh-screen-raw.json", STOCK_HASH)
    fit = pinned(BENCH/"batch-272-fused-inverse.json", FIT_HASH)
    high = pinned(BENCH/"batch-282-fresh-scalar-raw.json", report["b282_cases_sha256"])
    assert high["points"] == report["points"]
    cosine = tuple(map(F, stock["profiles"][47]["cos_exact_dyadic"][:29]))
    selected = next(x for x in fit["fits"] if x["degree"] == 15)
    inverse = tuple(F(int(n), 2**40) for n in selected["quantized_monomial_numerators_in_2^-40"])
    assert candidate["denominator_bits"] == 60 and candidate["left_log_scale"] == 19
    on_t2 = [tuple(F(i, 2**60) for i in row) for row in candidate["factor_chebyshev_numerators_on_T2"]]
    assert len(on_t2) == 2 and all(len(row) == 8 for row in on_t2)
    error = sum(abs(x-y) for x, y in zip(coeff_product(*on_t2), cosine[::2], strict=True))
    assert error < F("7.45e-14")
    d = F(f*q[6]*q[7]**2*q[8]**4)
    scales8 = [F(2)**(19*8), d*F(q[9], 2**19)**8]
    coeffs = [tuple(c for x in row for c in (x,F(0)))[:-1] for row in on_t2]
    for poly, scale in zip(coeffs, scales8, strict=True):
        model = plan(q, 13, f, poly, True, scale)
        assert model["first_non_strict"] is None and model["modeled_output_q"] == 9
        assert model["requested_scale_satisfied"]

    # Propagate only the factor fit on the original B277 real chart.
    err = F(fit["high_sine"]["errors_after_base_and_each_double_angle_upper"][0])
    full_cosine = [F(v) for v in stock["profiles"][47]["cos_exact_dyadic"]]
    err += sum(map(abs, full_cosine[29:]))
    additional = error
    for _ in range(3):
        additional *= 4+4*err+2*additional
        err = 4*err+2*err**2
    interval = F(41, 64)
    assert F(fit["stock_sine_magnitude_upper"])+err+additional < interval
    lip = derivative_bound(inverse, interval)
    assert lip < F("20.762")
    assert lip*additional < F(1,10**10)

    pair = report["transparent"]
    base, changed = pair["stock"], pair["factored"]
    old = json.loads((BENCH/"batch-285-scalar-trace-raw.json").read_text())
    assert base == old["candidate"]["transparent"]
    assert base["stock_output_matches"] and base["transparent"] and changed["transparent"]
    assert base["status"] == changed["status"] == "numerical_failure"
    assert changed["shared_power_degrees"] == [1,2,4,8]
    b, c = base["stages"], changed["stages"]
    for name in ("input","shift","T2","T4","T8"):
        assert b[name] == c[name]
    for name, level in (("factor_left",9),("factor_right",9),("cosine",8),("angle1",7),
                        ("angle2",6),("angle3",5),("inverse",1)):
        assert c[name]["q_level"] == level
        if name not in ("factor_left","factor_right"):
            assert b[name]["scale_hex"] == c[name]["scale_hex"]
    for name, predicted8 in zip(("factor_left","factor_right"), scales8, strict=True):
        actual8 = exact_hex(c[name]["scale_hex"])**8
        assert abs(actual8-predicted8) < predicted8/2**100
    assert abs(exact_hex(c["cosine"]["scale_hex"])**8-d) < d/2**100

    actual_x = stage_values(c["shift"])
    branches = [stage_values(c[k]) for k in ("factor_left","factor_right")]
    for key, y, coefficients in zip(("factor_left","factor_right"), branches, coeffs, strict=True):
        compare(c[key]["local_error"], max_error(y, [app_poly(coefficients, v) for v in actual_x]))
    combined = stage_values(c["cosine"])
    compare(c["cosine"]["local_error"], max_error(combined, [x*y for x, y in zip(*branches, strict=True)]))
    compare(changed["cosine_error_against_stock_clear"], max_error(combined, [app_poly(cosine,z) for z in actual_x]))
    target = [complex(x["target"]) for x in report["points"]]
    for arm in (base, changed):
        prior = stage_values(arm["stages"]["cosine"])
        for name in ("angle1","angle2","angle3"):
            stage = arm["stages"][name]
            values = stage_values(stage)
            compare(stage["local_error"], max_error(values, [2*z*z-1 for z in prior]))
            prior = values
        tail = arm["stages"]["inverse"]
        values = stage_values(tail)
        compare(tail["local_error"], max_error(values, [horner(inverse,z) for z in prior]))
        compare(arm["max_error_to_inverse_rms"], max_error(values, target))
        assert max_error(values, target) > report["gate"]
    bank = report["rlk"]
    assert bank["seeded_wire"]["native_bytes"] == 27527296 and bank["expanded_coefficient_bytes"] == 55050240
    assert (bank["q_level"], bank["p_level"], bank["rows"]) == (13,0,14)
    return {"raw_sha256": sha256(raw).hexdigest(), "exact_real_factor_l1_error": str(error),
            "additional_ideal_real_inverse_error_below": "1/10000000000",
            "stock_trace_matches_b285": True, "candidate_power_degrees": changed["shared_power_degrees"],
            "transparent_stock_max_complex_error": base["max_error_to_inverse_rms"],
            "transparent_factored_max_complex_error": changed["max_error_to_inverse_rms"],
            "fresh_attempted": False, "shared_seeded_key_bytes": bank["seeded_wire"]["native_bytes"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = replay(RAW)
    if args.verify:
        assert data == json.loads(RECEIPT.read_text()), "B289 factor receipt changed"
    else:
        print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))
