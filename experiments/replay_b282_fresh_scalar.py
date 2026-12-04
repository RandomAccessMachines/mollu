"""Replay public diagnostics and native scalar boundary observations."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isclose, isfinite, pi, sin, sqrt
from pathlib import Path

from experiments.execution_provenance import is_digest, strict_json


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-282-fresh-scalar-raw.json"
SUMMARY = ROOT / "benchmarks/batch-282-fresh-scalar-replay.json"
SOURCE = "f3581829ae7e1b1ae35c8f8b6e2fbe1c3dbebbea"


def bound_file(path, expected):
    raw = (ROOT/path).read_bytes()
    assert sha256(raw).hexdigest() == expected
    return raw


def words(row):
    result = [complex(x, y) for x, y in row]
    assert len(result) == 20
    assert all(isfinite(z.real) and isfinite(z.imag) for z in result)
    return result


def peak(observed, expected):
    return max(abs(a-b) for a, b in zip(observed, expected, strict=True))


def close(a, b):
    return isclose(a, b, rel_tol=2e-11, abs_tol=8e-13)


def same_summary(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(same_summary(value, expected[key])
                                                         for key, value in actual.items())
    if isinstance(actual, float):
        # Only the descriptive errors vary with floating-point evaluation.
        return isfinite(actual) and isfinite(expected) and close(actual, expected)
    return actual == expected


def scalar_target(cos, inverse, z):
    x = z-1/72
    p, q = 1, x
    out = float(cos[0])
    for c in cos[1:]:
        out += float(c)*q
        p, q = q, 2*x*q-p
    for _ in range(3):
        out = 2*out*out-1
    return out, horner(inverse, out)


def horner(coefficients, x):
    out = 0
    for c in reversed(coefficients):
        out = out*x+float(c)
    return out


def check_stages(receipt, cosine, inverse, incoming, sine_target, output_target):
    sine = words(receipt["sine"])
    out = words(receipt["inverse"])
    assert receipt["sine_q"] == 5 and receipt["inverse_q"] == 1
    assert receipt["sine_scale_exact"] and receipt["inverse_scale_exact"]
    assert receipt["sine_scale_hex"] == receipt["inverse_scale_hex"] == "0x1p+20"
    assert receipt["status"] == "numerical_failure"

    clear = [scalar_target(cosine, inverse, z) for z in incoming]
    clear_sine, clear_out = zip(*clear, strict=True)
    assert peak(words(receipt["clear_sine_from_decoded_input"]), clear_sine) < 1e-12
    assert peak(words(receipt["clear_inverse_from_decoded_input"]), clear_out) < 1e-11
    errors = {
        "max_clear_phase_to_inverse_error": peak(clear_out, output_target),
        "max_sine_arithmetic_error": peak(sine, clear_sine),
        "max_sine_including_input_error": peak(sine, sine_target),
        "max_inverse_total_error": peak(out, output_target),
    }
    overflow = receipt.get("ideal_inverse_diagnostic_outside_binary64", 0)
    if overflow:
        assert overflow == len(sine) == len(receipt["ideal_inverse_from_native_sine_bigfloat_hex"])
        for z in sine:
            r = max(F(abs(z.real)), F(abs(z.imag)))
            leading_margin = abs(inverse[-1])-sum(abs(c)*r**(j-15) for j, c in enumerate(inverse[:-1]))
            assert r**15*leading_margin > 2**1025
    else:
        ideal_from_native = [horner(inverse, z) for z in sine]
        assert peak(words(receipt["ideal_inverse_from_native_sine"]), ideal_from_native) < 1e-9
        errors["max_inverse_arithmetic_error"] = peak(out, ideal_from_native)
    assert all(close(v, receipt[k]) for k, v in errors.items())
    assert errors["max_inverse_total_error"] > 5e-4
    return errors | {"max_sine_amplitude": max(map(abs, sine)), "clear_inverse_binary64_overflow_count": overflow}


def replay(path):
    raw = path.read_bytes()
    x = strict_json(raw)
    assert x["schema"] == "mollu/b282/fresh-scalar/v1" and x["source_revision"] == SOURCE
    assert x["status"] == "numerical_failure" and x["gate"] == 5e-4
    bound_file("research/batches/282-fresh-scalar-spec.md", x["spec_sha256"])
    high = strict_json(bound_file("benchmarks/batch-281-wide-energy-replay.json", x["high_geometry_sha256"]))
    high = high["geometry_and_prices"]
    q, p = x["q"], x["p"]
    assert q == high["high_q"] and p == high["high_p"]
    assert (x["slots"], x["input_level"], x["input_scale"]) == (32, 13, 2**20)
    a = F(x["chart_amplitude"])
    d = F(2**51*741451, 1099511922689)
    assert a == F(high["strict_chart_amplitude"]) == 14*d*d*2**19/(q[0]*q[1])
    stock = strict_json(bound_file("benchmarks/batch-268-stock-refresh-screen-raw.json",
                                   "80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab"))
    fits = strict_json(bound_file("benchmarks/batch-272-fused-inverse.json",
                                  "62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955"))
    cosine = [F(c) for c in stock["profiles"][47]["cos_exact_dyadic"][:29]]
    chosen = next(fit for fit in fits["fits"] if fit["degree"] == 15)
    inverse = [F(int(n), 2**40) for n in chosen["quantized_monomial_numerators_in_2^-40"]]
    nominal, sine_target, final_target = [], [], []
    roster = [(i, e) for i in [-16, -3, 0, 3, 16] for e in [F(-1), F(-249, 256), F(0), F(1)]]
    for point, (i, e) in zip(x["points"], roster, strict=True):
        assert (i, e) == (point["carry"], F(point["energy"]))
        input_value = float((i+a*e)/18)
        target = 8/sqrt(float(9+7*e))
        assert input_value == point["input"] and target == point["target"]
        nominal.append(complex(input_value))
        sine_target.append(complex(sin(2*pi*float(a)*float(e))))
        final_target.append(complex(target))
    encoded, fresh = words(x["encoded_plaintext"]), words(x["fresh_input"])
    assert close(peak(encoded, nominal), x["max_input_rounding_error"])
    assert close(peak(fresh, encoded), x["max_fresh_encryption_error"])
    rlk = x["relinearization_key"]
    assert (rlk["rows"], rlk["q_level"], rlk["p_level"]) == (14, 13, 0)
    moduli = tuple(q[:14]+p)
    polynomial_header = 16+8*len(moduli)
    overhead = 16+8*14+32+14*(8+polynomial_header)
    payload = 16384*len(moduli)*14*8
    tight = 16384*sum((prime-1).bit_length() for prime in moduli)*14//8
    frame = rlk["seeded_wire"]
    native_bytes = payload+overhead
    assert frame["name"] == "relinearize_q13" and is_digest(frame["sha256"])
    assert (frame["native_coefficient_bytes"], frame["native_bytes"]) == (payload, native_bytes)
    assert (frame["tight_coefficient_bytes"], frame["tight_with_native_headers_bytes"]) == (tight, tight+overhead)
    assert native_bytes == 27527296 and 2*payload == rlk["expanded_coefficient_bytes"]
    return {"raw_sha256": sha256(raw).hexdigest(),
            "native_seeded_key_bytes": native_bytes,
            "max_complex_input_rounding_error": peak(encoded, nominal),
            "max_complex_fresh_encryption_error": peak(fresh, encoded),
            "ideal_from_nominal_clear_output_error": peak(
                [scalar_target(cosine, inverse, z)[1] for z in nominal], final_target),
            "fresh": check_stages(x["fresh"], cosine, inverse, fresh, sine_target, final_target),
            "transparent": check_stages(x["transparent_control"], cosine, inverse, encoded, sine_target, final_target)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, nargs="?", default=RAW)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay(args.raw)
    if args.verify:
        if not same_summary(result, strict_json(SUMMARY.read_bytes())):
            parser.exit(1, "B282 replay differs from the archived summary\n")
    else:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
