"""Enclose the frozen B272 stock-sine and fused inverse RMS scalar model."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform

from experiments import certified_precision as iv


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/272-fused-inverse-spec.md"
RECEIPT = ROOT / "benchmarks/batch-272-fused-inverse.json"
STOCK = ROOT / "benchmarks/batch-268-stock-refresh-screen-raw.json"
B170 = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
STOCK_SHA = "80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab"
B170_SHA = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
Q0, Q1 = 36028797017456641, 9007199253921793
A = Fraction(7 << 102, Q0 * Q1)
GUARD = Fraction(41, 64)
DEGREES = (5, 7, 11, 15, 23, 31)
SIN_CELLS = 2048
FIT_CELLS = 4096
COEFFICIENT_UNIT = 1 << 40
GATE = Fraction(1, 2000)
U = iv.FIXED_UNIT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_pinned(path, digest):
    if sha(path) != digest:
        raise ValueError(f"unexpected source receipt {path.name}")
    return json.loads(path.read_text())


def enclosing(lo, hi):
    return iv.interval(lo)[0], iv.interval(hi)[1]


def scale(value, scalar):
    return iv.mul(value, iv.interval(scalar))


def div_positive(numerator, denominator):
    if denominator[0] <= 0:
        raise ValueError("interval denominator must be strictly positive")
    return (min(x * U // y for x in numerator for y in denominator),
            max(-(-x * U // y) for x in numerator for y in denominator))


def eight_over_sqrt(value):
    if value[0] <= 0:
        raise ValueError("nonpositive square-root interval")
    lo = math.isqrt(value[0] * U)
    hi = math.isqrt(value[1] * U) + 1
    return (8 * U * U) // hi, -(-(8 * U * U) // lo)


def cosine_series(angle):
    """Taylor polynomial through degree 54 and enclosure on |angle| ≤ 7/2."""
    if iv.magnitude(angle) > Fraction(7, 2):
        raise ValueError("cosine angle outside declared Taylor interval")
    even = iv.mul(angle, angle)
    term = total = iv.interval(1)
    for k in range(1, 28):
        term = iv.neg(iv.div_int(iv.mul(term, even), (2*k - 1) * 2*k))
        total = iv.add(total, term)
    remainder = iv.interval(Fraction(7, 2)**56 / math.factorial(56))[1]
    return iv.add(total, (-remainder, remainder))


def arcsine_series(s):
    if s < 0:
        return iv.neg(arcsine_series(-s))
    if s > GUARD:
        raise ValueError("arcsine outside guarded interval")
    term = total = iv.interval(s)
    even = iv.interval(s*s)
    for n in range(60):
        term = iv.div_int(scale(iv.mul(term, even), (2*n + 1)**2), 2*(n + 1)*(2*n + 3))
        if n < 59:
            total = iv.add(total, term)
    # term is the first omitted term. Successive term ratios are ≤ s².
    tail = div_positive(term, iv.interval(1 - s*s))[1]
    return total[0], total[1] + tail


def radicand(s, theta):
    return iv.add(iv.interval(9), scale(div_positive(arcsine_series(s), theta), 7))


def chart_bounds(theta):
    gmin_fixed = radicand(-GUARD, theta)[0]
    gmin = Fraction(gmin_fixed, U)
    sqrt_gmin = Fraction(math.isqrt(gmin_fixed * U), U)
    theta_min = Fraction(theta[0], U)
    # Derivatives of 9 + 7 asin(s)/theta on the guard interval.
    inverse_root = Fraction(4, 3)
    if 1 - GUARD**2 < Fraction(3, 4)**2:
        raise ValueError("invalid derivative denominator bound")
    g1 = 7 * inverse_root / theta_min
    g2 = 7 * GUARD * inverse_root**3 / theta_min
    h1 = 4*g1 / (gmin * sqrt_gmin)
    h2 = 6*g1*g1 / (gmin*gmin * sqrt_gmin) + 4*g2 / (gmin * sqrt_gmin)
    return iv.round_up(h1), iv.round_up(h2)


def horner(coefficients, x):
    result = coefficients[-1]
    for c in reversed(coefficients[:-1]):
        result = result*x + c
    return result


def clenshaw(coefficients, x):
    one_ahead = two_ahead = 0.
    for c in reversed(coefficients[1:]):
        one_ahead, two_ahead = 2*x*one_ahead - two_ahead + c, one_ahead
    return x*one_ahead - two_ahead + coefficients[0]


def stock_comparison(stock, control, pi):
    exact_cos = tuple(map(Fraction, stock["cos_exact_dyadic"]))
    fixed_cos = tuple(map(iv.interval, exact_cos))
    arc = tuple(map(float, map(Fraction, stock["inverse_exact_dyadic"])))
    e_scale = float(A) * stock["qdiff"]
    energies = tuple(Fraction(2*i, SIN_CELLS) - 1 for i in range(SIN_CELLS + 1))
    # The exact base cosine repeats every eight carries. The stock polynomial
    # is still evaluated independently at every one of the 33 sectors.
    cosine = {
        offset: [cosine_series(scale(pi, (offset + A*e - Fraction(1, 4))/4)) for e in energies]
        for offset in range(-4, 4)
    }
    reference = [8 / math.sqrt(9 + 7*float(e)) for e in energies]
    maxima = {"base": Fraction(0), "stock_arc7_then_inverse15": 0., "ideal_arc_then_inverse15": 0.}
    sine_samples = []
    for carry in range(-16, 17):
        targets = cosine[(carry + 4) % 8 - 4]
        for i, (e, target) in enumerate(zip(energies, targets, strict=True)):
            z = (carry + A*e - Fraction(1, 4))/18
            if abs(z) > 1:
                raise ValueError("stock Chebyshev input outside unit interval")
            value = iv.chebyshev(fixed_cos, iv.interval(z))
            maxima["base"] = max(maxima["base"], iv.magnitude(iv.sub(value, target)))
            sine = (value[0] + value[1]) / (2*U)
            for _ in range(3):
                sine = 2*sine*sine - 1
            chart = horner(arc, sine) / e_scale
            approximation = clenshaw(control, chart)
            maxima["stock_arc7_then_inverse15"] = max(maxima["stock_arc7_then_inverse15"],
                                                       abs(approximation - reference[i]))
            if not math.isfinite(approximation):
                raise ValueError("nonfinite separate baseline")
            sine_samples.append((carry, e, sine, reference[i]))
    maxima["ideal_arc_then_inverse15"] = max(abs(clenshaw(control, float(e)) - exact)
                                            for e, exact in zip(energies, reference, strict=True))

    _, d2 = iv.derivative_bounds(exact_cos, Fraction(1), 18)
    # The second derivative of the reference cosine has magnitude ≤ (pi/4)^2 < 1.
    cushion = iv.round_up((2*A/SIN_CELLS)**2 * (d2 + 1) / 8)
    epsilon = maxima["base"] + cushion
    propagated = [epsilon]
    for _ in range(3):
        epsilon = iv.round_up(4*epsilon + 2*epsilon**2)
        propagated.append(epsilon)
    observed = {key: value for key, value in maxima.items() if key != "base"}
    return epsilon, sine_samples, {
        "grid_nodes": len(sine_samples), "base_grid_error_upper": str(maxima["base"]),
        "base_interpolation_cushion": str(cushion),
        "errors_after_base_and_each_double_angle_upper": list(map(str, propagated)),
        "control_grid_errors_binary64": observed,
    }


def fit_chebyshev(degree):
    length = degree + 1
    angles = [math.pi*(i + .5)/length for i in range(length)]
    theta = 2*math.pi*float(A)
    values = [8/math.sqrt(9 + 7*math.asin(float(GUARD)*math.cos(t))/theta) for t in angles]
    return tuple(Fraction((1 if k == 0 else 2)*math.fsum(v*math.cos(k*t)
                          for v, t in zip(values, angles, strict=True))/length) for k in range(length))


def monomial(cheb):
    # Express T_k(s/guard) as a polynomial in s, using exact arithmetic.
    coefficients = [Fraction(0)] * len(cheb)
    previous, current = [Fraction(1)], [Fraction(0), 1/GUARD]
    for weight in cheb:
        for i, coefficient in enumerate(previous):
            coefficients[i] += weight * coefficient
        following = [Fraction(0)] + [(2/GUARD)*v for v in current]
        for i, coefficient in enumerate(previous):
            following[i] -= coefficient
        previous, current = current, following
    return coefficients


def fit_record(degree, chebyshev, grid, sine_samples, stock, h1, h2, epsilon, sine_slack):
    exact = monomial(chebyshev)
    numerators = [round(c * COEFFICIENT_UNIT) for c in exact]
    coefficients = [Fraction(c, COEFFICIENT_UNIT) for c in numerators]
    floats = list(map(float, coefficients))
    i, e, s, target = max(sine_samples, key=lambda row: abs(horner(floats, row[2]) - row[3]))
    peak = abs(horner(floats, s) - target)
    fixed_stock = tuple(iv.interval(Fraction(c)) for c in stock["cos_exact_dyadic"])
    sine = iv.chebyshev(fixed_stock, iv.interval((i + A*e - Fraction(1, 4))/18))
    for _ in range(3):
        squared = iv.mul(sine, sine)
        sine = iv.sub(iv.add(squared, squared), iv.interval(1))
    witnessed = iv.interval(coefficients[-1])
    for c in reversed(coefficients[:-1]):
        witnessed = iv.add(iv.mul(witnessed, sine), iv.interval(c))
    witness_error = iv.sub(witnessed, eight_over_sqrt(iv.interval(9 + 7*e)))

    grid_upper = Fraction(0)
    grid_lower = Fraction(0)
    witness = None
    for s, target in grid:
        error = iv.sub(iv.interval(horner(coefficients, s)), target)
        grid_upper = max(grid_upper, iv.magnitude(error))
        lower = iv.min_magnitude(error)
        if lower > grid_lower:
            grid_lower, witness = lower, s
    _, p2 = iv.derivative_bounds(chebyshev, Fraction(1), GUARD)
    p2 += sum(k*(k - 1)*abs(coefficients[k] - exact[k])*GUARD**(k - 2)
              for k in range(2, degree + 1))
    cushion = iv.round_up((2*GUARD/FIT_CELLS)**2 * (p2 + h2)/8)
    fit_upper = grid_upper + cushion
    composite = iv.round_up(fit_upper + h1*epsilon)
    additional_sine = max(Fraction(0), min(sine_slack, (GATE - composite)/h1))
    return {
        "degree": degree, "depth": degree.bit_length(),
        "interpolation_chebyshev": list(map(str, chebyshev)),
        "quantized_monomial_numerators_in_2^-40": list(map(str, numerators)),
        "maximum_abs_monomial_coefficient": str(max(map(abs, coefficients))),
        "absolute_monomial_sum_at_guard": str(iv.round_up(sum(abs(c)*GUARD**k
                                                              for k, c in enumerate(coefficients)))),
        "fit_grid_error_upper": str(grid_upper), "fit_grid_witness_lower": str(grid_lower),
        "fit_grid_witness_s": str(witness), "fit_interpolation_cushion": str(cushion),
        "fit_uniform_error_upper": str(fit_upper), "model_uniform_error_upper": str(composite),
        "stock_input_sample_max_error_binary64": peak,
        "stock_input_witness": {"carry": i, "chart_e": str(e), "error_lower": str(iv.min_magnitude(witness_error))},
        "additional_real_sine_error_budget_if_alone": str(additional_sine),
        "qualifies_ideal_scalar_model": composite <= GATE,
    }


def run(previous):
    stock = read_pinned(STOCK, STOCK_SHA)["profiles"][47]
    if stock["literal"] != {"nominal_degree": 64, "double_angles": 3, "inverse_degree": 7} or \
            stock["sqrt_2pi"] != 1 or stock["k"] != 18 or len(stock["cos_exact_dyadic"]) != 64:
        raise ValueError("incorrect stock sine profile")
    b170 = read_pinned(B170, B170_SHA)
    if b170["domain"] != [1/32, 1/4] or len(b170["chebyshev"]) != 16:
        raise ValueError("incorrect inverse RMS baseline")
    pi_lo, pi_hi = iv.pi_enclosure()
    pi = enclosing(pi_lo, pi_hi)
    theta = scale(pi, 2*A)
    if not 0 < theta[0] < theta[1] or Fraction(theta[1], U) >= pi_lo/2:
        raise ValueError("principal angle is not injective")
    epsilon, sine_samples, stock_record = stock_comparison(stock, b170["chebyshev"], pi)
    theta_hi = Fraction(theta[1], U)
    sine_max = iv.round_up(theta_hi - theta_hi**3/6 + theta_hi**5/120 + epsilon)
    if sine_max >= GUARD:
        raise ValueError("cannot establish the stock sine output lies in the guard interval")
    h1, h2 = chart_bounds(theta)
    abscissas = [GUARD*Fraction(2*i - FIT_CELLS, FIT_CELLS) for i in range(FIT_CELLS + 1)]
    grid = [(s, eight_over_sqrt(radicand(s, theta))) for s in abscissas]
    fits = []
    for i, degree in enumerate(DEGREES):
        cheb = fit_chebyshev(degree) if previous is None else \
            tuple(map(Fraction, previous["fits"][i]["interpolation_chebyshev"]))
        if len(cheb) != degree + 1:
            raise ValueError("incorrect archived fit degree")
        fits.append(fit_record(degree, cheb, grid, sine_samples, stock, h1, h2, epsilon, GUARD - sine_max))
    selected = min(((x["depth"], x["degree"]) for x in fits if x["qualifies_ideal_scalar_model"]), default=None)
    return {
        "schema": "mollu/b272-fused-inverse/v1", "spec_sha256": sha(SPEC), "source_sha256": sha(Path(__file__)),
        "stock_sha256": STOCK_SHA, "b170_sha256": B170_SHA,
        "fit_environment": previous["fit_environment"] if previous else {
            "python": platform.python_version(), "os": platform.system(), "arch": platform.machine(),
        },
        "ideal_scalar_contract": {"a": str(A), "q0": Q0, "q1": Q1, "carry_interval_inclusive": [-16, 16],
                                  "chart_interval": [-1, 1], "sine_guard": str(GUARD), "gate": str(GATE),
                                  "rounding_interval_bits": iv.FIXED_BITS, "fit_cells": FIT_CELLS},
        "high_sine": stock_record, "stock_sine_magnitude_upper": str(sine_max),
        "inverse_sine_derivative_upper": str(h1), "inverse_sine_d2_upper": str(h2),
        "separate_depth_after_shared_sine": 7,
        "selected_degree": selected[1] if selected else None,
        "modeled_polynomial_levels_saved": 7 - selected[0] if selected else 0,
        "fits": fits,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    previous = json.loads(RECEIPT.read_text()) if args.verify else None
    if previous is not None and (previous["spec_sha256"] != sha(SPEC) or previous["source_sha256"] != sha(Path(__file__))):
        raise ValueError("stale specification or scalar replay code")
    result = run(previous)
    if args.verify:
        if previous != result:
            raise ValueError("fused inverse RMS receipt mismatch")
    else:
        with RECEIPT.open("x") as target:
            json.dump(result, target, indent=2, allow_nan=False)
            target.write("\n")
    for row in result["fits"]:
        print(row["degree"], row["depth"], float(Fraction(row["model_uniform_error_upper"])),
              row["stock_input_sample_max_error_binary64"])
    print(f"selected degree {result['selected_degree']}, levels saved {result['modeled_polynomial_levels_saved']}")


if __name__ == "__main__":
    main()
