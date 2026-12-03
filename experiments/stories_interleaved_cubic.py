"""Generate the exact degree-three interleaved lookup fixture."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from math import comb, factorial
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
B089 = ROOT / "benchmarks/batch-089-two-token-lut.json"
ORIGIN = -77
LAST_BIN = 77
CELLS = 128
CELL_WIDTH = 8
SCALE = 1 << 17
GAP_SCALE = 1 << 40
GAP_RADIUS = 19
BIN_WIDTH = Fraction(1, 4)
TAIL = 12
LOCAL_RADIUS = Fraction(3, 8)
NODES = tuple(Fraction(index, 8) for index in (-3, -1, 1, 3))


def sigmoid_interval(x):
    """Enclose sigmoid(x) − 1/2 over the rationals."""
    if x == 0:
        return Fraction(0), Fraction(0)
    with localcontext() as context:
        context.prec = 80
        exponential = (-Decimal(x.numerator) / Decimal(x.denominator)).exp()
        lower = Fraction(exponential.next_minus())
        upper = Fraction(exponential.next_plus())
    return 1 / (1 + upper) - Fraction(1, 2), 1 / (1 + lower) - Fraction(1, 2)


def lagrange_polynomials(nodes):
    """Return each Lagrange basis polynomial in ascending coefficient order."""
    basis = []
    for pivot in nodes:
        coefficients = [Fraction(1)]
        for node in nodes:
            if node == pivot:
                continue
            updated = [Fraction(0)] * (len(coefficients) + 1)
            for degree, coefficient in enumerate(coefficients):
                term = coefficient / (pivot - node)
                updated[degree] -= node * term
                updated[degree + 1] += term
            coefficients = updated
        basis.append(coefficients)
    return basis


def weighted_interval(intervals, weights):
    lower, upper = Fraction(0), Fraction(0)
    for (left, right), weight in zip(intervals, weights, strict=True):
        endpoints = left * weight, right * weight
        lower += min(endpoints)
        upper += max(endpoints)
    return lower, upper


def quantized_cubic(index):
    left = index * BIN_WIDTH
    if left >= TAIL:
        return [SCALE // 2, 0, 0, 0]
    if left + BIN_WIDTH <= -TAIL:
        return [-SCALE // 2, 0, 0, 0]
    centre = left + BIN_WIDTH / 2
    nodes = [centre + node for node in NODES]
    samples = [sigmoid_interval(node) for node in nodes]
    global_coefficients = [
        weighted_interval(samples, weights)
        for weights in zip(*lagrange_polynomials(nodes), strict=True)
    ]
    words = [0] * len(nodes)
    for degree in reversed(range(len(words))):
        # Compensate the Taylor coefficient at the cell centre for all
        # higher global coefficients already rounded.
        higher_weights = [comb(k, degree) * centre ** (k - degree)
                          for k in range(degree, len(words))]
        ends = weighted_interval(global_coefficients[degree:], higher_weights)
        rounded_higher = sum(word * weight
                             for word, weight in zip(words[degree:], higher_weights, strict=True))
        lower, upper = (round(SCALE * endpoint - rounded_higher) for endpoint in ends)
        if lower != upper:
            raise ValueError(f"ambiguous coefficient rounding in cell {index}, degree {degree}")
        words[degree] = lower
    return words


def check_fold(table):
    folded = {}
    for index, row in enumerate(table, start=ORIGIN):
        wraps, cell = divmod(index, CELLS)
        words = tuple((-word if wraps % 2 else word) for word in row)
        if folded.setdefault(cell, words) != words:
            raise ValueError(f"incompatible signed rows at cell {index}")
    if len(folded) != CELLS:
        raise ValueError("missing folded cell")


def bounds(b089):
    # x² ranges from 0 to 9/64. The nodal product is
    # (x² − 1/64)(x² − 9/64), with its minimum at x² = 5/64.
    product = max(abs((t - NODES[0] ** 2) * (t - NODES[1] ** 2))
                  for t in (Fraction(0), Fraction(5, 64), LOCAL_RADIUS ** 2))
    # With z = tanh(g/2), f'''' = z(2 − 3z²)(1 − z²)/4.
    derivative = Fraction(1, 2)
    interpolation = derivative * product / factorial(len(NODES))
    quantization = sum(LOCAL_RADIUS ** i for i in range(len(NODES))) / (2 * SCALE)
    # A complete clipped tail may be selected one full cell early.
    min_tail = TAIL - BIN_WIDTH
    tail_bound = Fraction(1, 100_000)
    if sum(min_tail ** i / factorial(i) for i in range(24)) <= 1 / tail_bound:
        raise ValueError("tail exponential lower bound is too small")
    uniform = max(interpolation + quantization, tail_bound)
    sensitivity = Fraction(b089["max_sum_abs_output_head_sensitivity"])
    gap_perturbation = Fraction(b089["exact_logit"]["max_finite_gap_error"]) / 4
    model = sensitivity * (uniform + gap_perturbation)
    values = {
        "source_gap_displacement": BIN_WIDTH,
        "local_radius": LOCAL_RADIUS,
        "fourth_derivative": derivative,
        "nodal_product": product,
        "interpolation": interpolation,
        "quantization": quantization,
        "clipped_tail": tail_bound,
        "centered_sigmoid_at_encoded_gap": uniform,
        "b089_gap_quantization_error_lipschitz_bound": gap_perturbation,
        "b089_head_sensitivity": sensitivity,
        "b089_feature_error": model,
    }
    return {
        "exact": {key: str(value) for key, value in values.items()},
        "decimal_approximation": {key: float(value) for key, value in values.items()},
    }


def torus_geometry(table, bounds_record):
    peaks = [max(abs(word) for word in column) for column in zip(*table, strict=True)]
    if any(word <= 0 or word > (1 << 62) for word in peaks):
        raise ValueError("empty or incompatible coefficient range")
    shifts = [((1 << 62) // word).bit_length() - 1 for word in peaks]
    gain = [Fraction(1 << (64 - shift), SCALE) for shift in shifts]
    total_gain = sum(multiplier * GAP_RADIUS ** degree for degree, multiplier in enumerate(gain))
    sensitivity = Fraction(bounds_record["exact"]["b089_head_sensitivity"])
    margin = Fraction(1, 2000) - Fraction(bounds_record["exact"]["b089_feature_error"])
    if margin <= 0:
        raise ValueError("uniform clear model exceeds the frozen feature budget")
    return shifts, {
        "maximum_word_magnitudes": peaks,
        "maximum_torus_phase_magnitudes": [str(Fraction(word << shift, 1 << 64))
                                            for word, shift in zip(peaks, shifts, strict=True)],
        "decoded_torus_coefficient_gains": [str(multiplier) for multiplier in gain],
        "decoded_uniform_gain_at_gap_radius": str(total_gain),
        "remaining_feature_margin": float(margin),
        "maximum_common_torus_error_for_remaining_feature_margin": float(margin / (sensitivity * total_gain)),
    }


def model_roster_screen(model_pairs, probes, table, torus):
    gaps_by_label = {probe["label"]: Fraction(probe["gap_word"], GAP_SCALE) for probe in probes}
    coefficient_gains = list(map(Fraction, torus["decoded_torus_coefficient_gains"]))
    envelope, phase_gain = Fraction(0), Fraction(0)
    for pair in model_pairs:
        gaps = [gaps_by_label[label] for label in pair["probes"]]
        powers = [[gap ** degree for degree in range(len(NODES))] for gap in gaps]
        intervals = []
        for gap, monomials, target in zip(gaps, powers, pair["target"], strict=True):
            first = (gap - BIN_WIDTH) // BIN_WIDTH
            last = (gap + BIN_WIDTH) // BIN_WIDTH
            errors = [sum(word * power for word, power in zip(table[index - ORIGIN], monomials, strict=True))
                      / SCALE - Fraction(target) for index in range(first, last + 1)]
            intervals.append((min(errors), max(errors)))
        head_gains = [sum(gain * abs(power) for gain, power in zip(coefficient_gains, monomials, strict=True))
                      for monomials in powers]
        for column in zip(*pair["head_weights"], strict=True):
            weights = list(map(Fraction, column))
            lower, upper = weighted_interval(intervals, weights)
            envelope = max(envelope, abs(lower), abs(upper))
            phase_gain = max(phase_gain, sum(abs(weight) * gain
                                            for weight, gain in zip(weights, head_gains, strict=True)))
    return {
        "sampled_feature_envelope_exact": str(envelope),
        "sampled_feature_envelope": float(envelope),
        "sampled_feature_gain_per_torus_error_exact": str(phase_gain),
        "sampled_feature_gain_per_torus_error": float(phase_gain),
    }


def make_fixture(b094_path):
    b094_raw = b094_path.read_bytes()
    b094 = json.loads(b094_raw)
    b089_raw = B089.read_bytes()
    b089_sha256 = sha256(b089_raw).hexdigest()
    if b094["schema"] != "mollu/batch-094/fixture/v1" or b094["b089_sha256"] != b089_sha256:
        raise ValueError("Batch 094 fixture is detached from the frozen Batch 089 inputs")
    if len(b094["probes"]) != 54 or len(b094["model_pairs"]) != 4:
        raise ValueError("incomplete Batch 094 sampling roster")
    probes = b094["probes"]
    if any(type(probe["gap_word"]) is not int or abs(probe["gap_word"]) > GAP_RADIUS * GAP_SCALE
           for probe in probes):
        raise ValueError("an encoded gap leaves the declared fixture domain")
    table = [quantized_cubic(index) for index in range(ORIGIN, LAST_BIN + 1)]
    check_fold(table)
    clear = bounds(json.loads(b089_raw))
    shifts, torus = torus_geometry(table, clear)
    return {
        "schema": "mollu/batch-097/fixture/v1",
        "b094_fixture_sha256": sha256(b094_raw).hexdigest(),
        "b089_sha256": b089_sha256,
        "signed_origin": ORIGIN,
        "table": table,
        "torus_shifts": shifts,
        "coefficient_scale": SCALE,
        "folded_cells": CELLS,
        "coarse_exponents_per_cell": CELL_WIDTH,
        "model_pairs": b094["model_pairs"],
        "probes": probes,
        "clear_error_bound": clear,
        "torus_noise": torus,
        "archived_model_roster_screen": model_roster_screen(b094["model_pairs"], probes, table, torus),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b094", type=Path, required=True)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    fixture = make_fixture(args.b094)
    document = json.dumps(fixture, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify is not None:
        if document.encode() != args.verify.read_bytes():
            raise ValueError("archived Batch 097 fixture disagrees with the exact replay")
        print("Batch 097 exact cubic fixture verified")
    else:
        print(document, end="")


if __name__ == "__main__":
    main()
