"""Rebuild the B250 wrap witness using its degree-4096 coefficient subring."""

import argparse
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from experiments.execution_provenance import require, strict_json
from experiments.stories_b219_small_field_receiver import fixture_bytes


RING_DEGREE = 16384
RING_ORDER = 2 * RING_DEGREE
SUBRING_DEGREE = RING_DEGREE // 4
SUBRING_ORDER = 2 * SUBRING_DEGREE
QUERY_COUNT = 32
FEATURE_COUNT = 64
ENERGY_STRIDE = SUBRING_DEGREE // FEATURE_COUNT
DEFAULT_RECEIPT = Path(__file__).resolve().parents[1] / "benchmarks/batch-250-split-rms-energy.json"


def center(word, modulus):
    word %= modulus
    return word if 2 * word < modulus else word - modulus


def inverse_subring(values, root, modulus):
    """Decimation-in-frequency inverse at the odd powers of root."""
    values = list(values)
    span = SUBRING_DEGREE
    while span > 1:
        half = span // 2
        factor = pow(root, -2 * (SUBRING_DEGREE // span), modulus)
        for start in range(0, SUBRING_DEGREE, span):
            weight = 1
            for i in range(start, start + half):
                a, b = values[i], values[i + half]
                values[i] = (a + b) % modulus
                values[i + half] = ((a - b) * weight) % modulus
                weight = weight * factor % modulus
        span //= 2

    width = SUBRING_DEGREE.bit_length() - 1
    scale = pow(SUBRING_DEGREE, -1, modulus)
    coefficients = []
    for k in range(SUBRING_DEGREE):
        reversed_index = int(f"{k:0{width}b}"[::-1], 2)
        coefficients.append(center(values[reversed_index] * scale * pow(root, -k, modulus), modulus))
    return coefficients


def evaluate(coefficients, root, modulus):
    result = 0
    for coefficient in reversed(coefficients):
        result = (result * root + coefficient) % modulus
    return result


def check_trace():
    # On Y=X^4, the feature shifts cancel every Y^k except multiples of 64.
    powers = [pow(5, QUERY_COUNT * j, SUBRING_ORDER) for j in range(FEATURE_COUNT)]
    for k in range(SUBRING_DEGREE):
        weights = {}
        for exponent in powers:
            turns, i = divmod(k * exponent, SUBRING_DEGREE)
            weights[i] = weights.get(i, 0) + (1 if turns % 2 == 0 else -1)
        actual = {i: value for i, value in weights.items() if value}
        expected = {k: FEATURE_COUNT} if k % ENERGY_STRIDE == 0 else {}
        require(actual == expected, f"wrong traced monomial at {k}")


def residual_words(rows, gain_bits, difference_bits):
    result = []
    for row in rows:
        gains = [
            round(Fraction((a << 16) + b, 1 << (33 - gain_bits)))
            for a, b in zip(*row["gain"], strict=True)
        ]
        features = []
        for i, differences in enumerate(row["differences"]):
            words = [round(Fraction(d, 1 << (13 - difference_bits))) for d in differences]
            mean_and_skip = row["mean"][i] + (row["skip_f13"][i] << 17)
            share = round(Fraction(mean_and_skip, 1 << (33 - gain_bits - difference_bits)))
            features.append(sum(a * b for a, b in zip(gains, words, strict=True)) + 8 * share)
        result.append(features)
    return result


def primitive_root(field):
    for base in range(2, field):
        root = pow(base, (field - 1) // RING_ORDER, field)
        if pow(root, RING_DEGREE, field) == field - 1:
            return root
    raise ValueError("no matching primitive root")


def check_witness(case, witness, rows):
    gain_bits, difference_bits = case["gain_difference_bits"]
    field, q0, dropped = (witness[k] for k in ("field", "q0", "dropped_prime"))
    scale = pow(dropped, -1, field)
    unit = 1 << (gain_bits + difference_bits)
    residuals = residual_words(rows, gain_bits, difference_bits)
    root = pow(primitive_root(field), 4, field)
    values = [None] * SUBRING_DEGREE
    for sign in (1, -1):
        for j in range(SUBRING_DEGREE // 2):
            root_index = ((sign * pow(5, j, SUBRING_ORDER) % SUBRING_ORDER) - 1) // 2
            require(values[root_index] is None, "duplicate subring root")
            values[root_index] = scale * residuals[j % QUERY_COUNT][j // QUERY_COUNT] % field
    lifted = inverse_subring(values, root, field)

    # Compute the surviving coefficients by direct negacyclic convolution.
    traced = []
    for k in range(0, SUBRING_DEGREE, ENERGY_STRIDE):
        square = sum(
            a * lifted[(k - i) % SUBRING_DEGREE] * (1 if i <= k else -1)
            for i, a in enumerate(lifted)
        )
        traced.append(FEATURE_COUNT * square)
    traced[0] -= center(9 * unit * unit * scale * scale, field)
    lowered = [center(word, q0) for word in traced]
    require(sum(a != b for a, b in zip(traced, lowered, strict=True)) ==
            witness["wrapped_energy_coefficients"], "wrap count differs")
    require(max(map(abs, traced)) == witness["zero_error_canonical_energy_peak"], "peak differs")

    wrong = []
    for i, residual in enumerate(residuals):
        query_root = pow(root, pow(5, i, SUBRING_ORDER) * ENERGY_STRIDE, field)
        expected = (sum(word * word for word in residual) - 9 * unit * unit) * scale**2 % field
        require(evaluate(traced, query_root, field) == expected, "unwrapped readout differs")
        observed = evaluate(lowered, query_root, field)
        if expected != observed:
            wrong.append({"tokens": rows[i]["tokens"], "expected": expected, "actual": observed})
    require(len(wrong) == witness["wrong_query_field_energies"], "gate count differs")
    require(wrong[0] == witness["first_wrong_query"], "first witness differs")
    print(f"Field {field}: {witness['wrapped_energy_coefficients']} wraps and {len(wrong)} wrong queries")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    receipt = strict_json(parser.parse_args().receipt.read_bytes())
    fixture = fixture_bytes()
    require(sha256(fixture).hexdigest() == receipt["fixture_sha256"], "B219 fixture differs")
    rows = strict_json(fixture)["rows"]
    check_trace()
    cases = [receipt["best_one"], receipt["best_two"], receipt["best_two"]]
    for case, witness in zip(cases, receipt["canonical_early_drop_witnesses"], strict=True):
        check_witness(case, witness, rows)


if __name__ == "__main__":
    main()
