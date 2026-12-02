"""Replay a fixed-point FFN screen with two exact modular polynomial bases."""

import argparse
from fractions import Fraction
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import platform

import numpy as np

from experiments import stories_ffn_integrated as integrated
from experiments import stories_ffn_screen as screen
from experiments.rns_joint import is_prime


INPUT_SCALES = (16, 32, 64, 128)
GATE_SCALES = (32, 64, 128, 256, 512)
OTHER_SCALES = (128, 256, 512, 1024)
LANE_CAPS = (40, 45, 50, 55, 60)
BATCHING_ORDER = 32768


def even_power_coefficients(profile):
    gate_scale = profile["gate_scale"]
    chebyshev = profile["chosen"]["chebyshev"]
    degree = profile["chosen"]["degree"]
    if (degree != len(chebyshev) - 1 or degree % 2 != 0
            or chebyshev[1] != gate_scale / 2 or any(chebyshev[3::2])):
        raise ValueError("expected a shared even polynomial plus the exact half-linear term")
    powers = [Fraction(0)] * len(chebyshev)
    basis, previous = [1], []
    for i, coefficient in enumerate(chebyshev):
        for k, co in enumerate(basis):
            if i != 1:  # Keep the odd term exact in both integer approximations.
                powers[k] += Fraction(coefficient) * co / gate_scale**k
        if i == 0:
            next_poly = [0, 1]
        else:
            next_poly = [0] + [2 * co for co in basis]
            for k, co in enumerate(previous):
                next_poly[k] -= co
        previous, basis = basis, next_poly
    if any(powers[1::2]):
        raise ValueError("Chebyshev conversion changed parity")
    return powers[::2]


def integer_basis(count, central):
    """(Coefficients in G squared, positive denominator) for each basis element."""
    basis = [([1], 1)]
    for i in range(1, count):
        previous, _ = basis[-1]
        poly = [0] + previous
        root = (i - 1)**2 if central else 0
        for k, coefficient in enumerate(previous):
            poly[k] -= root * coefficient
        basis.append((poly, math.factorial(2*i) // 2 if central else 1))
    return basis


def compile_activation(target, gate_scale, basis):
    normalized = [[Fraction(a, gate_scale**(2*(i-k))) for k, a in enumerate(poly)]
                  for i, (poly, _) in enumerate(basis)]
    leading = [Fraction(gate_scale**(2*i), q) for i, (_, q) in enumerate(basis)]
    remainder = target.copy()
    emitted = [Fraction(0)] * len(basis)
    for i in reversed(range(len(remainder))):
        coefficient = remainder[i]
        emitted[i] = coefficient / leading[i]
        for j, value in enumerate(normalized[i]):
            remainder[j] -= coefficient * value
    if any(remainder):
        raise ValueError("integer basis failed to reproduce the reference polynomial")
    return normalized, leading, emitted


def integer_values(gate, basis):
    square = gate * gate
    for values, denominator in basis:
        poly = values[-1]
        for coefficient in reversed(values[:-1]):
            poly = poly * square + coefficient
        if denominator != 1 and np.any(poly % denominator):
            raise ValueError("basis value is not an integer on an integer input")
        yield poly // denominator


def quantize_projection(x, weights, scales):
    sx, sg, sw = scales
    return (screen.rounded(x, sx), screen.rounded(weights["w1"], sg),
            screen.rounded(weights["w3"], sw), screen.rounded(weights["w2"], sw))


def find_denominator(reference, target, projected, scales, basis):
    sx, sg, sw = scales
    x, w1, w3, w2 = projected
    dg = sx * sg
    gate = screen.projection(x, w1) / dg
    up = screen.projection(x, w3) / (sx * sw)
    down = w2.T / sw
    residual_odd = (up * gate / 2) @ down - reference
    normalized, factors, coordinates = compile_activation(target, dg, basis)
    columns = np.array([(up * np.polynomial.polynomial.polyval(
        gate**2, list(map(float, p)))) @ down for p in normalized]).reshape(len(basis), -1)
    total = np.linalg.norm(reference)
    row_norm = np.maximum(np.linalg.norm(reference, axis=1), 2**-20)
    low_exponent = (2 * dg).bit_length() - 1
    high_exponent = 2 * (len(basis)-1) * dg.bit_length() + 32
    for exponent in range(low_exponent, high_exponent):
        d = 1 << exponent
        codes = [round(c * d) for c in coordinates]
        if not codes[-1]:
            continue  # Keep the highest even term in the frozen program.
        co = np.array([float(c * f / d) for c, f in zip(codes, factors, strict=True)])
        residual = residual_odd + (co @ columns).reshape(reference.shape)
        aggregate = float(np.linalg.norm(residual) / total)
        worst = float(np.max(np.linalg.norm(residual, axis=1) / row_norm))
        if (math.isfinite(aggregate) and math.isfinite(worst)
                and aggregate <= integrated.RESERVE[0] and worst <= integrated.RESERVE[1]):
            return d, codes, reference + residual
    return None


def exact_numerators(projected, activation, scales, basis):
    sx, sg, sw = scales
    x, w1, w3, w2 = (words.astype(object) for words in projected)
    gate, up = x @ w1.T, x @ w3.T
    denominator, codes = activation
    odd = denominator // (2*sx*sg)
    g = np.arange(2 * len(basis) - 1, dtype=object)
    # Values at degree+1 consecutive integers give the fixed divisor
    # through integral finite differences and the Newton basis.
    fixed_divisor = math.gcd(*(g * odd + sum(c * term for c, term in
                                           zip(codes, integer_values(g, basis), strict=True))))
    up_content = math.gcd(*w3.ravel())
    content = [math.gcd(*row) * fixed_divisor * up_content for row in w2]
    words = (up * (gate * odd + sum(c * term for c, term in
                                   zip(codes, integer_values(gate, basis), strict=True)))) @ w2.T
    if any(c == 0 for c in content) or np.any(words % content):
        raise ValueError("exact output content does not divide the numerator")
    return words // content, content, denominator * (sx * sw) * sw, fixed_divisor


def select(reference, rows, weights, target, basis):
    width_best, chosen, passing = None, None, 0
    for scales in itertools.product(INPUT_SCALES, GATE_SCALES, OTHER_SCALES):
        projected = quantize_projection(rows, weights, scales)
        found = find_denominator(reference, target, projected, scales, basis)
        if found is None:
            continue
        denominator, codes, approximation = found
        numerators, contents, scale, divisor = exact_numerators(projected, (denominator, codes), scales, basis)
        exact_output = (numerators * contents).astype(float) / scale
        if np.max(np.abs(exact_output - approximation)) > 1e-10:
            raise ValueError("calibration integer reconstruction differs from numerical selection")
        score = integrated.metrics(exact_output, reference, integrated.RESERVE)
        if not score["passes"]:
            raise ValueError("calibration gate changes after exact reconstruction")
        passing += 1
        centers = (numerators.max(axis=0) + numerators.min(axis=0)) // 2
        width = 2 * np.max(np.abs(numerators - centers)) + 1
        if width_best is None or width < width_best:
            width_best = width
            chosen = {
                "scales": scales, "activation_denominator": denominator, "basis_codes": codes,
                "centers": centers.tolist(), "output_denominator": scale,
                "output_contents": contents, "activation_fixed_divisor": divisor,
                "calibration": score, "calibration_centered_width": width,
            }
    if chosen is None:
        raise ValueError("no integer configuration met calibration reserves")
    return {**chosen, "passing_projection_triplets": passing}


def lane_primes(width, bit_cap):
    product, primes = 1, []
    for candidate in range((1 << bit_cap) - BATCHING_ORDER + 1, 1 << (bit_cap-1), -BATCHING_ORDER):
        if is_prime(candidate):
            primes.append(candidate)
            product *= candidate
            if product >= width:
                return primes, product
    raise ValueError("insufficient batching primes")


def exact_compiled_crt(projected, chosen, basis, primes):
    x, w1, w3, w2 = (words.astype(object) for words in projected)
    dg = int(chosen["scales"][0] * chosen["scales"][1])
    product = math.prod(primes)
    answer = np.zeros((len(x), len(w2)), dtype=object)
    for p in primes:
        gate = ((x % p) @ (w1.T % p)) % p
        up = ((x % p) @ (w3.T % p)) % p
        square = (gate * gate) % p
        even = [0] * len(basis)
        for value, (poly, divisor) in zip(chosen["basis_codes"], basis, strict=True):
            reduced = value * pow(divisor, -1, p) % p
            for i, coefficient in enumerate(poly):
                even[i] = (even[i] + reduced * coefficient) % p
        gate_value = even[-1]
        for coefficient in reversed(even[:-1]):
            gate_value = (gate_value * square + coefficient) % p
        odd = chosen["activation_denominator"] // (2 * dg)
        gate_value = (gate_value + gate * odd) % p
        down = (w2.T * [pow(c, -1, p) for c in chosen["output_contents"]]) % p
        normalized = ((up * gate_value % p) @ down - chosen["centers"]) % p
        M = product // p
        answer = (answer + M * pow(M, -1, p) * normalized) % product
    half = product // 2
    return np.where(answer > half, answer - product, answer) + chosen["centers"]


def evaluate(chosen, full_rows, fresh_ref, clean_ref, clean_rows, weights, basis):
    projected = quantize_projection(full_rows, weights, chosen["scales"])
    numerators, contents, scale, divisor = exact_numerators(
        projected, (chosen["activation_denominator"], chosen["basis_codes"]), chosen["scales"], basis)
    if (contents, scale, divisor) != (chosen["output_contents"], chosen["output_denominator"],
                                     chosen["activation_fixed_divisor"]):
        raise ValueError("calibration and evaluation format differ")
    output = (numerators * contents).astype(float) / scale
    real_width = 2 * np.max(np.abs(numerators - chosen["centers"])) + 1
    labs = []
    for cap in LANE_CAPS:
        primes, product = lane_primes(chosen["calibration_centered_width"], cap)
        recombined = exact_compiled_crt(projected, chosen, basis, primes)
        mismatches = int(np.count_nonzero(recombined != numerators))
        if bool(mismatches) == (product >= real_width):
            raise ValueError("CRT range screen differs from the modular execution")
        labs.append({"bit_cap": cap, "primes": [str(p) for p in primes],
                     "product": str(product), "full_cohort_wrap_count": mismatches})
    limits = (screen.AGGREGATE_LIMIT, screen.ROW_LIMIT)
    selected = {**chosen,
                "basis_codes": [str(co) for co in chosen["basis_codes"]],
                "centers": [str(center) for center in chosen["centers"]],
                "activation_denominator": str(chosen["activation_denominator"]),
                "output_denominator": str(scale),
                "calibration_centered_width": str(chosen["calibration_centered_width"]),
                "held_out": integrated.metrics(output[integrated.NCAL:], fresh_ref, limits),
                "fresh_feature_subset": integrated.metrics(output[clean_rows], clean_ref, limits),
                "frozen_center_required_width_all": str(real_width),
                "prime_lanes_from_calibration": labs}
    return selected


def run(previous, fresh, profile_path):
    profile = json.loads(profile_path.read_text())
    content = {key: value for key, value in profile.items() if key != "profile_sha256"}
    if (integrated.profile_digest(content) != profile["profile_sha256"]
            or profile["calibration_manifest_sha256"] != sha256(previous.read_bytes()).hexdigest()):
        raise ValueError("stale calibration profile")
    _, _, prior, weights = screen.read_capture(previous)
    cal = {key: value[:integrated.NCAL] for key, value in prior.items()}
    _, _, _, reference, _ = screen.reference(cal, weights)
    target = even_power_coefficients(profile)
    locked = []
    for name, central in (("integer_powers", False), ("central_factorials", True)):
        basis = integer_basis(len(target), central)
        locked.append((name, basis, select(reference, cal["x"], weights, target, basis)))
    manifest, digest, observed, _ = screen.read_capture(fresh, integrated.PROMPTS, integrated.PROMPTS_HASH)
    if (manifest["weights"]["sha256"] != profile["weights_sha256"]
            or not np.array_equal(observed["x"][:integrated.NCAL], cal["x"])):
        raise ValueError("fresh capture changed the calibration input or public weights")
    _, _, _, y, _ = screen.reference(observed, weights)
    previously_seen = {row.tobytes() for row in prior["x"]}
    clean = [i for i in range(integrated.NCAL, len(y)) if observed["x"][i].tobytes() not in previously_seen]
    return {
        "schema": "mollu/batch-051/stories260k-exact-bases/v1", "profile_sha256": profile["profile_sha256"],
        "fresh_manifest_sha256": digest, "degree": profile["chosen"]["degree"],
        "independent_fresh_feature_rows": len(clean), "batching_order": BATCHING_ORDER,
        "projection_scales": [INPUT_SCALES, GATE_SCALES, OTHER_SCALES],
        "calibration_limits": integrated.RESERVE,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "arms": {name: evaluate(chosen, observed["x"], y[integrated.NCAL:], y[clean], clean, weights, basis)
                 for name, basis, chosen in locked},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--check", type=Path, help="compare outcomes with a recorded screen")
    args = parser.parse_args()
    result = json.dumps(run(args.previous, args.fresh, args.profile), indent=2, allow_nan=False)
    if args.check:
        expected, observed = json.loads(args.check.read_text()), json.loads(result)
        for receipt in (expected, observed):
            receipt.pop("environment")
        screen.check_value(observed, expected, "exact basis")
    print(result)


if __name__ == "__main__":
    main()
