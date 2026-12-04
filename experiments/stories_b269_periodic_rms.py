"""Exact sparse coefficient-ingress, collision and lift witnesses for B269."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import random


ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "benchmarks/batch-269-periodic-rms.json"
FROZEN_B170 = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
Q0, Q1, P0 = 36028797017456641, 9007199253921793, 9007199252840449
N, QUERIES, FEATURES = 8192, 32, 64
EPSILON = F(1, 100000)
GATE = F(1, 2000)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def chart_energies():
    path = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
    assert digest(path) == FROZEN_B170
    pairs = json.loads(path.read_bytes())["pairs"]
    assert len(pairs) == QUERIES
    return [(64 * F(p["model_energy"]) - 9) / 7 for p in pairs]


def mean_collision(energies):
    # Every feature in a query is the same positive dyadic in this witness.
    c, a, b = map(lambda n: F(n, 1024), (339, 291, 381))
    assert a * a + b * b == 2 * c * c

    def e(x):
        return (64 * (x * x + EPSILON) - 9) / 7

    # From rationalization, 1/t - 1/sqrt(t*t+eps) <= eps/(2*t**3).
    lower_mean_gap = (1 / a + 1 / b) / 2 - 1 / c - EPSILON * (1 / a**3 + 1 / b**3) / 4
    assert lower_mean_gap > 0
    assert min(energies) < e(a) < e(c) < e(b) < max(energies)
    lower_normalized_error = a * lower_mean_gap / 2
    assert lower_normalized_error > GATE
    assert (e(a) + e(b)) / 2 == e(c)
    return {"rows": {"all_constant": str(c), "alternating": [str(a), str(b)]},
            "chart": [str(e(x)) for x in (a, c, b)], "common_real_input_coefficient": str(e(c)),
            "desired_mean_gap_rational_lower_bound": str(lower_mean_gap),
            "inverse_error_lower_bound_at_one_witness": str(lower_mean_gap / 2),
            "normalized_residual_error_lower_bound_at_one_witness": str(lower_normalized_error)}


def center(x, q):
    return (x + q // 2) % q - q // 2


def multiply(a, b):
    n = len(a)
    out = [0] * n
    for i, u in enumerate(a):
        for j, v in enumerate(b):
            k = i + j
            out[k % n] += u * v if k < n else -u * v
    return out


def lift_trace_counterexample():
    n, q, big_q = 4, 17, 17 * 97
    secret = [1, 1, 0, 0]
    body, mask = [-8, 1, -8, 0], [8, 8, 0, 0]
    assert all(center(c, q) == c for c in body + mask)
    a = [x + y for x, y in zip(body, multiply(mask, secret), strict=True)]
    assert [x % q for x in a] == [0] * n
    assert [center(x, big_q) for x in a] == [0, q, 0, 0]
    # Average over 1 and X -> -X in the large ring. Only even coefficients survive.
    projection = [((x + (-1) ** i * x) * pow(2, -1, big_q)) % big_q for i, x in enumerate(a)]
    assert projection == [0] * n
    return {"n": n, "source_q": q, "raised_q": big_q, "body": body, "mask": mask, "secret": secret,
            "source_phase": [0] * n, "raised_phase": a, "raised_normalized_trace_phase": projection}


def roll(values, step):
    j = step % len(values)
    return values[j:] + values[:j]


def fold(values, stride, prime):
    x = values
    for units in (1, 2, 4, 8, 16, 32):
        x = [(a + b) % prime for a, b in zip(x, roll(x, units * stride), strict=True)]
    return x


def bit_reverse4(word):
    return int(f"{word:04b}"[::-1], 2)


def check_coefficient_maps():
    # 193 contains the 64th roots for the prospective degree-32 subring.
    # Both conjugacy orientations are needed to recover all 32 coordinates.
    prime = 193
    omega = next(w for w in range(2, prime) if pow(w, 32, prime) == prime - 1)
    assert pow(omega, 64, prime) == 1
    rng = random.Random(269)
    raw = [[rng.randrange(prime) ** 2 % prime for _ in range(FEATURES)] for _ in range(QUERIES)]

    for permute in (lambda q: q, lambda q: 16 * (q // 16) + bit_reverse4(q % 16)):
        expected = [0] * QUERIES
        for q, row in enumerate(raw):
            expected[permute(q)] = sum(row) % prime
        native_results = []

        for orientation in (1, -1):
            elements = [pow(omega, orientation * pow(5, j, 64), prime) for j in range(16)]
            image_i = pow(elements[0], 16, prime)
            assert image_i * image_i % prime == prime - 1
            assert {pow(y, 16, prime) for y in elements} == {image_i}
            ordinary_input = [raw[i % 32][i // 32 % FEATURES] for i in range(N // 2)]
            dual_input = [(raw[i % 16][i // 16 % FEATURES] + image_i * raw[i % 16 + 16][i // 16 % FEATURES]) % prime
                          for i in range(N // 2)]

            def convert(values, stride):
                masks = [[pow(elements[j % 16], permute((j + off) % stride), prime) for j in range(stride)]
                         for off in range(stride)]
                return [sum(masks[off][i % stride] * values[(i + off) % len(values)] for off in range(stride)) % prime
                        for i in range(len(values))]

            def poly_eval(y):
                return sum(a * pow(y, j, prime) for j, a in enumerate(expected)) % prime

            target = [poly_eval(elements[i % 16]) for i in range(N // 2)]
            for values, stride in ((ordinary_input, 32), (dual_input, 16)):
                after_map = convert(fold(values, stride, prime), stride)
                before_map = fold(convert(values, stride), stride, prime)
                assert before_map == after_map == target
            native_results.extend(zip(elements, target[:16], strict=True))

        assert len({y for y, _ in native_results}) == QUERIES
        reconstructed = [sum(v * pow(y, -q, prime) for y, v in native_results)
                         * pow(QUERIES, -1, prime) % prime for q in range(QUERIES)]
        assert reconstructed == expected

    return {"model_prime": prime, "primitive_order_64_root": omega, "physical_slots": N // 2,
            "orientations": 2, "layouts": 2, "coefficient_orders_checked": ["natural", "within-half-bit-reversal"],
            "same_phase_and_feature_fold_commutation": True, "independent_coefficients_recovered": QUERIES}


def scale_budget(energies):
    delta = F(7 * 2**102, Q1)
    chart_extreme = max(map(abs, energies))
    # The B267 tag leads to multiplying the original coefficients by two.
    k = (F(Q0, 8 * (1 << 51)) + F(1, 2)).numerator // (F(Q0, 8 * (1 << 51)) + F(1, 2)).denominator
    original_lo = k * delta * (chart_extreme - GATE) / Q0
    shrunk_hi = k * delta * (chart_extreme + GATE) / (2 * Q0)
    assert k == 2 and original_lo > F(1, 8) > shrunk_hi
    max_shared_exponent = max(j for j in range(90, 108) if k * F(7 * 2**j, Q1) * (chart_extreme + GATE) / Q0 < F(1, 8))
    assert max_shared_exponent == 101

    return {"ring_q": [Q0, Q1], "basis_p": [P0], "strict_ratio": 8, "coefficient_multiplier": k,
            "b265_scale": str(delta), "archived_chart_peak": str(chart_extreme),
            "original_peak_lower_bound": str(original_lo), "one_bit_smaller_peak_upper_bound": str(shrunk_hi),
            "max_power_exponent_2s_plus_w": max_shared_exponent, "possible_exponent_splits": [
                {"log_residual_scale_before_square": s, "log_diagonal_scale": max_shared_exponent - 2 * s}
                for s in (40, 41, 42, 43, 44)],
            "scope": "Exact modeled transformed chart coefficients; excludes additional native and refresh errors"}


def operation_prices():
    # One positive non-wrapping BSGS decomposition for a complete diagonal set.
    # This remains valid before F, when actual full-slot inputs need not have period p.
    bank_q1 = 393392
    seeded_q1_coefficients = 393216
    result = {}
    for period in (32, 16):
        baby = list(range(1, 4))
        giant = list(range(4, period, 4))
        assert {a + b for a in [0] + baby for b in [0] + giant} == set(range(period))
        result[str(period)] = {"plain_diagonals": period, "baby": baby, "giant": giant,
                               "q1_rotation_calls_context_free": len(baby) + len(giant),
                               "new_q1_seeded_serialized_bytes_if_no_reuse": bank_q1 * (len(baby) + len(giant)),
                               "new_q1_seeded_coefficient_bytes_if_no_reuse": seeded_q1_coefficients * (len(baby) + len(giant))}
    return {"extra_q1_diagonal_maps": result, "q0_feature_rotations_retained": 8,
            "q1_to_q0_rescales": 1, "omitted_normalization_path_stage": "Final high-chain slots-to-coefficients",
            "comparison_limit": "Conditional on native correspondence and functional evaluation. Distinct material may overlap the high CtS bank."}


def quantized_diagonal_envelope(energies):
    # Parseval gives ||slotPoly||_1 <= sqrt(2 sum_j |z_j|^2), using both root orientations.
    # Each rounded length-2p diagonal contributes at most u * ||slotPoly||_1
    # per coefficient. Its baby/giant placement only permutes or negates coefficients.
    # Round the bound upward to an integer multiple of 10^-9.
    unit = 10**9
    uncentered_shift = F(9, 7) - 64 * EPSILON / 7

    def rounded_cap(period, bits, shift):
        square = (F(period, 2 ** (bits + 1)) ** 2
                  * 2 * sum((abs(e + shift) + GATE) ** 2 for e in energies))
        scaled = square * unit**2
        lo = isqrt(scaled.numerator // scaled.denominator)
        hi = lo + (lo**2 < scaled)
        assert F(hi, unit) ** 2 >= square
        return hi

    rows = [{"period": period, "log_diagonal_scale": bits,
             "late_center_cap_in_one_billionths": rounded_cap(period, bits, uncentered_shift),
             "early_center_cap_in_one_billionths": rounded_cap(period, bits, F(0))}
            for period in (32, 16) for bits in (21, 19, 17, 15, 13)]
    return {"rows": rows, "coefficient_unit": "energy chart",
            "conditions": "Ideal canonical embedding and exact public-diagonal coefficient rounding; separate from input encoding, switched noise, rescaling, normalization and inverse approximation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    energies = chart_energies()
    report = json.dumps({"b170_sha256": FROZEN_B170, "b267_primitive_profile": "Strict-Q0-tag-2^51, ratio eight",
                         "spec_sha256": digest(ROOT / "research/batches/269-periodic-rms-spec.md"),
                         "collision": mean_collision(energies), "phase_lift": lift_trace_counterexample(),
                         "geometric_model": check_coefficient_maps(), "input_scale": scale_budget(energies),
                         "quantized_diagonal_envelope": quantized_diagonal_envelope(energies),
                         "work": operation_prices()}, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        assert RESULT.read_text() == report
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
