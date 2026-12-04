"""Independent held-out witness and fixed-layout phase/width audit for B329."""

import argparse
from fractions import Fraction as Q
import json
from math import isqrt
from pathlib import Path

from experiments.review_b324_energy_bands import EPS64, FIT, PERTURB, load, owner_factors, physical_rows, quantized, require
from experiments.review_b326_phase import blocks, from_slots, negacyclic_product, price, root, slot_order, verify_schedule


ROOT = Path(__file__).resolve().parents[1]


def chart_words(release, coarse):
    return [[v * (r - 16 * v) for r, v in zip(ur, vr, strict=True)] for ur, vr in zip(release, coarse, strict=True)]


def held_witness(audit, fitted, gamma, numerator, local):
    q, tokens, feature, sign = audit["row_tokens_feature_perturbation_sign"]
    scale = 2**160
    energy = Q(sum(local[q]), 2**38)
    value = 64 * scale**2 / (energy + EPS64)
    floor = isqrt(value.numerator // value.denominator)
    slope = Q(numerator[q][feature], 2**24) * gamma[feature]
    a, b = sorted(slope * (Q(x, scale) + sign * PERTURB) - fitted[q][0][feature] for x in (floor, floor + 1))
    lower = max(a, -b, 0)
    require(lower > FIT and lower * 10**12 // 1 == audit["error_lower_in_1e-12"], "fixed endpoint witness did not fail")
    return q, tokens, feature, sign


def relaxed_budget(n, t, peak, report):
    q_floor = 2 * peak + 1
    smallest = next(x for x in range(2*n + 1, 2*n*10, 2*n)
                    if all(x % trial for trial in range(2, isqrt(x) + 1)))
    q_min = (t + 1) * smallest
    wraps = (peak + q_min // 2) // q_min
    require(wraps < t and wraps == report["compact_budget"]["maximum_absolute_wrap_multiple_over_relaxed_profiles"], "wrap may vanish")
    request = 32768 // n + 1
    t_bits = t.bit_length()
    product_bits = q_floor.bit_length()
    low_ceiling, high_ceiling = (1 << t_bits) - 1, (1 << (product_bits - t_bits)) - 1
    require(low_ceiling * high_ceiling >= q_floor,
            "relaxed bit lower bound is valid but the displayed width pair cannot attain it")
    minimum = price(n, low_ceiling, high_ceiling, request)
    baseline = report["ckks_original_packed_recurrent_bytes"][1]
    unit = n // 4
    most_bits_cost = (baseline - 1) // unit
    possible = []
    for bits0 in range(t_bits, 62):
        bits1 = min(61, (most_bits_cost - bits0) // (request + 1) - bits0)
        if bits1 < smallest.bit_length():
            continue
        a, b = (1 << bits0) - 1, (1 << bits1) - 1
        possible.append([a*b, price(n, a, b, request), bits0, bits1])
    largest = max(possible)
    expected = report["compact_budget"]
    require(largest == expected["largest_product_below_packed_ckks_bytes_and_widths"] and largest[0] < q_floor,
            "a relaxed sub-baseline basis may be feasible")
    require([minimum, t_bits, product_bits-t_bits] == expected["optimistic_minimum_recurrent_bytes_and_widths"],
            "wrong modeled minimum")
    return {"tensor_q_product_floor": q_floor, "modeled_byte_floor": minimum,
            "two_separate_difference_streams_only_bytes": price(n, low_ceiling, high_ceiling, request - 1)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "benchmarks/batch-329-release-anchor.json")
    args = parser.parse_args()
    archive = json.loads(args.source.read_text())["cases"]
    rows, model = load()
    factors = list(map(owner_factors, rows))
    gamma, targets, _ = physical_rows(rows, model, factors)
    r, u, coarse_fail, v = ([quantized(*r, *q) for r in factors] for q in ((10, 12), (11, 13), (4, 13), (5, 12)))
    fail = archive["F4/F13"]["held_fitted_witness"]
    q, tokens, f, sign = held_witness(fail, targets, gamma, u, chart_words(r, coarse_fail))
    require(tokens == rows[q]["tokens"], "wrong held witness tokens")
    local = chart_words(r, v)
    energies = [sum(row) for row in local]
    streams = {tuple(Q(round(row[1][col][h] * 2**b), 2**b) for row in factors for col in range(64))
               for h in range(8) for b in (12, 13)}
    require(len(streams) == 16, "separate difference stream count differs")
    results = {"held_witness": [q, tokens, f, sign]}
    for n, report in archive["F5/F12"]["ring_points"].items():
        n, t = int(n), report["t"]
        psi, order = root(n, t), slot_order(n)
        ri, vi = (from_slots(blocks(words, n), t, psi, order) for words in (r, v))
        tensor = negacyclic_product(vi, [x - 16 * y for x, y in zip(ri, vi, strict=True)])
        verify_schedule({**report["literal_tensor"], "n": n, "q": report["q"]}, tensor,
                        energies * (n // 32), blocks(local, n), t, psi, order)
        results[str(n)] = relaxed_budget(n, t, max(map(abs, tensor)), report)
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    main()
