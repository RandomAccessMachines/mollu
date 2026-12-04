"""Exact upper bound on the scale of the stock upper giant after rescale."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod

from stories_b283_scale_budget import BENCH, FIT_HASH, FIXED, ROOT, STOCK_HASH, pinned, split_primes
from stories_b284_prime_scout import monomial_rows


UNIT = 4096
GROUPS = (
    ((6,), F(1, 8)),
    ((6, 7), F(1, 4)),
    ((6, 7, 8), F(1, 2)),
    ((2, 6, 7, 8, 9, 10), F(1)),
    ((2, 3, 6, 7, 8, 9, 10, 11), F(2)),
    ((2, 3, 4, 6, 7, 8, 9, 10, 11, 12), F(4)),
)
OUTPUT = BENCH / "batch-287-upper-giant.json"
SPEC = ROOT / "research/batches/287-upper-giant-spec.md"


def floor_log_scaled(x):
    return (x**UNIT).bit_length()-1


def replay():
    stock = pinned(BENCH/"batch-268-stock-refresh-screen-raw.json", STOCK_HASH)
    fit = pinned(BENCH/"batch-272-fused-inverse.json", FIT_HASH)
    cosine = tuple(map(F, stock["profiles"][47]["cos_exact_dyadic"][:29]))
    selected = next(row for row in fit["fits"] if row["degree"] == 15)
    inverse = tuple(F(int(n), 2**40) for n in selected["quantized_monomial_numerators_in_2^-40"])
    # Rows enclose log ratios of eighth-power scales.
    guard = monomial_rows(cosine, inverse)[11]
    assert guard == (0, 0, -8, -16, -32, -64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 120, -8)

    first = split_primes()
    floors = list(map(floor_log_scaled, first))
    group_numerators = [sum(floors[:len(indices)]) for indices, _ in GROUPS]
    assert group_numerators == [65536, 136486, 214668, 459953, 628491, 802772]
    fixed_width = floor_log_scaled(prod(FIXED))
    assert fixed_width == 774143

    # Decompose the log(T*q9/S16), where T^8 = F*q6*q7^2*q8^4
    # and S16 = F^16/(q13^8*q12^4*q11^2*q10).
    f_term = F(1, 8)-16
    target = (0, 0, 0, 0, F(1, 8), F(1, 4), F(1, 2), 1, 1, 2, 4, 8)
    weighted = tuple(8+F(guard[j], 8)-sum(w for indices, w in GROUPS if j in indices)
                     for j in range(2, 14))
    assert all(w > 0 for _, w in GROUPS) and weighted == target

    # The gain floor makes the new scalar width at most the old
    # fixed-endpoint budget plus f-20. The sole inverse guard has z
    # coefficient -8 and reaches its relaxed maximum at z = 33.
    correction = sum(w*F(v, UNIT) for v, (_, w) in zip(group_numerators, GROUPS, strict=True))
    upper24 = 8*(430-F(fixed_width, UNIT)+4) + 33 - F(guard[15], 8)*24 + f_term*24-correction
    slope = 8-F(guard[15], 8)+f_term
    assert upper24 == F(101059, 8192) < 13 and slope == -F(183, 8)
    return {
        "schema": "mollu/b287-upper-giant-bound/v1",
        "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
        "fixed_q0_q1_original_q14_p": list(FIXED),
        "log_floor_denominator": UNIT,
        "fixed_product_log_floor_numerator": fixed_width,
        "first_splitting_primes": first,
        "prime_log_floor_numerators": floors,
        "guard_row_zero_based_index": 11,
        "inverse_guard_exponents": list(guard),
        "width_weight": 8,
        "inverse_guard_weight": "1/8",
        "distinct_lower_groups": [
            {"indices": list(indices), "floor_numerator": v, "weight": str(w)}
            for v, (indices, w) in zip(group_numerators, GROUPS, strict=True)
        ],
        "upper_log2_scale_at_f24": str(upper24),
        "upper_log2_scale_slope_per_input_log": str(slope),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert result == json.loads(OUTPUT.read_text()), "B287 exact certificate changed"
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
