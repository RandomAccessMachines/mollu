"""Replay the ordinary fixed-denominator integer fold on the B132 fixture."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import factorial
from pathlib import Path

from experiments.stories_categorical_cubic import B089, ROOT
from experiments.stories_terminal_packed_attention import verify_fixture


FIXTURE = ROOT / "benchmarks/batch-132-terminal-packed-attention-fixture.json"
GAP_FRACTIONS = range(9, 14)
COEFFICIENT_FRACTIONS = (16, 20, 24)
DEGREE = 47
GATE = Fraction(1, 2000)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def valuation(word):
    assert word
    return (word & -word).bit_length() - 1


def gate_numerator(coefficients, gap, gap_fraction):
    """Return S**d times P(gap/S) using one common coefficient scale."""
    degree = len(coefficients) - 1
    previous, current = 1, gap
    value = coefficients[0] << (degree * gap_fraction)
    for k, coefficient in enumerate(coefficients[1:], 1):
        value += (coefficient * current) << ((degree - k) * gap_fraction)
        previous, current = current, 2 * gap * current - (previous << (2 * gap_fraction))
    return value


def difference_check(coefficients, gap_fraction, coefficient_fraction, value_fraction, row):
    """Check a leading-coefficient bound on a local consecutive input grid."""
    witnesses = []
    for h, polynomial in enumerate(coefficients):
        degree = max(k for k, coefficient in enumerate(polynomial) if coefficient)
        leading = polynomial[degree]
        f = next(f for f in range(64) if (row["u"][h][f] - row["v"][h][f]) % 2)
        difference = row["u"][h][f] - row["v"][h][f]
        assert 0 < degree < (1 << gap_fraction)
        # Fixed contributions from other heads and the mean vanish under this
        # difference. The values at these gaps are synthetic, with this real D.
        samples = [
            difference * gate_numerator(polynomial[: degree + 1], gap, gap_fraction)
            for gap in range(degree + 1)
        ]
        while len(samples) > 1:
            samples = [y - x for x, y in zip(samples, samples[1:])]
        expected = difference * factorial(degree) * (leading << (degree - 1))
        if samples != [expected]:
            raise ValueError("finite difference failed to recover the leading monomial")
        numerator_valuation = valuation(expected)
        witness = {
            "degree": degree,
            "head": h,
            "feature": f,
            "unary_difference": difference,
            "unary_fixture_tokens": row["tokens"],
            "first_normalized_gap_word": 0,
            "last_normalized_gap_word": degree,
            "highest_quantized_chebyshev_numerator": leading,
            "monomial_leading_valuation": valuation(leading) + degree - 1 - coefficient_fraction,
            "factorial_valuation": valuation(factorial(degree)),
            "difference_numerator": str(expected),
            "difference_numerator_valuation": numerator_valuation,
            "minimum_denominator_exponent": max(
                0, gap_fraction * degree + coefficient_fraction + value_fraction - numerator_valuation
            ),
        }
        witnesses.append(witness)
    return max(witnesses, key=lambda witness: witness["minimum_denominator_exponent"])


def profile(fit, rows, value_fraction, input_gap_fraction, gap_fraction, coefficient_fraction):
    coefficients = [
        [round(Fraction(c) * (1 << coefficient_fraction)) for c in head]
        for head in fit["coefficients"]
    ]
    if any(len(head) != DEGREE + 1 or any(head[::2]) for head in coefficients):
        raise ValueError("expected the archived degree-47 odd basis")
    gate_exponent = gap_fraction * DEGREE + coefficient_fraction
    nominal_exponent = gate_exponent + value_fraction
    denominator = 1 << nominal_exponent
    outputs = []
    for row in rows:
        gaps = [
            round(Fraction(word << gap_fraction, radius << input_gap_fraction))
            for word, radius in zip(row["gap_words"], fit["radii"], strict=True)
        ]
        if any(abs(gap) > 1 << gap_fraction for gap in gaps):
            raise ValueError("gap lies outside the declared normalized domain")
        gates = [
            gate_numerator(head, gap, gap_fraction)
            for head, gap in zip(coefficients, gaps, strict=True)
        ]
        for f, target in enumerate(row["real_target"]):
            u = [head[f] for head in row["u"]]
            v = [head[f] for head in row["v"]]
            mean = sum(a + b for a, b in zip(u, v, strict=True)) << (gate_exponent - 1)
            numerator = mean + sum((a - b) * g for a, b, g in zip(u, v, gates, strict=True))
            error = abs(Fraction(numerator, denominator) - Fraction(target))
            outputs.append((numerator, error, row["tokens"], f, gaps, u, v, target))
    min_word = min(outputs, key=lambda output: output[0])
    max_word = max(outputs, key=lambda output: output[0])
    odd_word = min(
        (output for output in outputs if output[0]),
        key=lambda output: valuation(output[0]),
    )
    max_error = max(outputs, key=lambda output: output[1])
    cancelled = min(nominal_exponent, valuation(odd_word[0]))
    reduced_exponent = nominal_exponent - cancelled
    minimum, maximum = min_word[0] >> cancelled, max_word[0] >> cancelled
    crt_product = 2 * max(abs(minimum), abs(maximum)) + 1

    def witness(output):
        numerator, error, tokens, feature, _, _, _, target = output
        return {
            "tokens": tokens,
            "feature": feature,
            "centered_numerator": str(numerator >> cancelled),
            "error_against_binary64": str(error),
            "target_binary64_hex": target.hex(),
        }

    return {
        "gap_fraction": gap_fraction,
        "coefficient_fraction": coefficient_fraction,
        "realized_degrees": [
            max(k for k, coefficient in enumerate(head) if coefficient)
            for head in coefficients
        ],
        "passes_finite_gate": max_error[1] <= GATE,
        "max_error_witness": witness(max_error),
        "nominal_denominator_exponent": nominal_exponent,
        "common_denominator_exponent": reduced_exponent,
        "minimum_centered_numerator": witness(min_word),
        "maximum_centered_numerator": witness(max_word),
        "minimum_crt_product": str(crt_product),
        "minimum_crt_product_bits": crt_product.bit_length(),
        "common_denominator_witness": {
            **witness(odd_word),
            "valuation_before_reduction": valuation(odd_word[0]),
            "normalized_gap_words": odd_word[4],
            "value_words_previous": odd_word[5],
            "value_words_current": odd_word[6],
        },
        "independent_head_finite_difference": difference_check(
            coefficients, gap_fraction, coefficient_fraction, value_fraction, rows[0]
        ),
    }


def report():
    archive, pairs = verify_fixture(FIXTURE)
    rows = list(pairs.values())
    fixture = json.loads(FIXTURE.read_bytes())
    profiles = [
        profile(
            archive["selected_ckks"], rows, fixture["value_frac"],
            fixture["gap_frac"], g, b,
        )
        for g in GAP_FRACTIONS
        for b in COEFFICIENT_FRACTIONS
    ]
    passing = sorted(
        (p for p in profiles if p["passes_finite_gate"]),
        key=lambda p: (int(p["minimum_crt_product"]), p["gap_fraction"], p["coefficient_fraction"]),
    )
    return {
        "schema": "mollu/batch-134/integer-gate-width/v1",
        "source_sha256": digest(Path(__file__)),
        "fixture_sha256": digest(FIXTURE),
        "archive_sha256": digest(B089),
        "scope": "exact dyadic polynomial and fold, one common centered output, no recoding",
        "gate": str(GATE),
        "query_pairs_including_warmup": len(rows),
        "features_per_pair": 64,
        "profiles": profiles,
        "smallest_passing_profile": (
            {k: passing[0][k] for k in (
                "gap_fraction", "coefficient_fraction",
                "common_denominator_exponent", "minimum_crt_product_bits",
            )}
            if passing else None
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = json.dumps(report(), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.verify:
        if args.verify.read_text() != result:
            raise ValueError("Batch 134 integer gate width replay differs")
        print("Batch 134 integer gate width verified")
    else:
        print(result, end="")
