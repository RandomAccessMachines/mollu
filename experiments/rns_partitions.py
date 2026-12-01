"""Exact CRT switch arithmetic and a prefix grouping cost model."""

import argparse
import json
import math
import random
from fractions import Fraction
from pathlib import Path

from experiments.foundations import add, centered, decrypt_phase, encrypt_phase, multiply


def greedy(primes, cap):
    groups = []
    start, product = 0, 1
    for i, prime in enumerate(primes):
        if prime > cap:
            raise ValueError("a prime exceeds the product cap")
        if product * prime > cap:
            groups.append((start, i))
            start, product = i, 1
        product *= prime
    if primes:
        groups.append((start, len(primes)))
    return groups


def minimum_groups(primes, cap):
    """Independent exact prefix dynamic program."""
    products = [1]
    for prime in primes:
        products.append(products[-1] * prime)
    optimum = [0]
    for end in range(1, len(products)):
        optimum.append(1 + min(
            optimum[start] for start in range(end)
            if products[end] <= cap * products[start]
        ))
    return optimum


def validate_exact(seed=2026005, trials=64):
    rng = random.Random(seed)
    primes, aux, degree = (17, 19, 23, 29), 1361, 4
    q = math.prod(primes)
    qp = q * aux
    grouped_moduli = [math.prod(primes[i:j]) for i, j in greedy(primes, aux // 4)]
    idempotents = [(q // g) * pow(q // g, -1, g) for g in grouped_moduli]
    largest_observed, largest_bound = 0, Fraction(0)
    for _ in range(trials):
        source = tuple(rng.choice((-1, 0, 1)) for _ in range(degree))
        target = tuple(rng.choice((-1, 0, 1)) for _ in range(degree))
        message = tuple(rng.randrange(-3, 4) for _ in range(degree))
        body, mask = encrypt_phase(message, source, q, rng)
        switched = (tuple(aux * x for x in body), (0,) * degree)
        switched_error = (0,) * degree
        for modulus, idempotent in zip(grouped_moduli, idempotents, strict=True):
            digit = tuple(centered(x, modulus) for x in mask)
            local_error = tuple(rng.choice((-1, 0, 1)) for _ in range(degree))
            scaled_key = tuple((aux * idempotent * s + e) % qp for s, e in zip(source, local_error, strict=True))
            row = encrypt_phase(scaled_key, target, qp, rng)
            switched = tuple(add(x, multiply(digit, y, qp), qp) for x, y in zip(switched, row, strict=True))
            switched_error = add(switched_error, multiply(digit, local_error, qp), qp)
        ideal = tuple((aux * x + e) % qp for x, e in zip(message, switched_error, strict=True))
        if decrypt_phase(switched, target, qp) != ideal:
            raise AssertionError("CRT phase reconstruction failed")
        lowered = tuple(tuple((x - centered(x, aux)) // aux for x in poly) for poly in switched)
        after = decrypt_phase(lowered, target, q)
        observed = max(abs(centered(value - expected, q)) for value, expected in zip(after, message, strict=True))
        bound = Fraction(degree * sum((g - 1) // 2 for g in grouped_moduli), aux) + Fraction(1 + sum(map(abs, target)), 2)
        if observed > bound:
            raise AssertionError("centered-lowering noise estimate failed")
        largest_bound = max(largest_bound, bound)
        largest_observed = max(largest_observed, observed)
    return {
        "q_factors": primes, "aux": aux, "degree": degree, "digits": grouped_moduli,
        "seed": seed, "trials": trials, "max_observed_phase_error": largest_observed,
        "max_modeled_phase_error": float(largest_bound),
    }


def compare(report, auxiliary):
    q = report["bootstrap_q"]
    n = report["ring_degree"]
    p = math.prod(auxiliary)
    output = {
        "auxiliary_primes": auxiliary,
        "log2_qp": math.log2(math.prod(q) * p),
        "cap": p // 4,
        "profiles": [],
    }
    for name, layout, moduli in (
        ("timed-two-56", [(i, min(i + 2, len(q))) for i in range(0, len(q), 2)], report["bootstrap_p"]),
        ("two-42-fixed", [(i, min(i + 2, len(q))) for i in range(0, len(q), 2)], auxiliary),
        ("one-56", [(i, i + 1) for i in range(len(q))], report["bootstrap_p"][:1]),
        ("two-42-unequal", greedy(q, p // 4), auxiliary),
    ):
        prefix_rows = [sum(start < length for start, _ in layout) for length in range(len(q) + 1)]
        if name == "two-42-unequal" and prefix_rows != minimum_groups(q, p // 4):
            raise AssertionError("the greedy partition differs from exact prefix optima")
        digits = [math.prod(q[start:end]) for start, end in layout]
        output["profiles"].append({
            "name": name, "group_ranges_half_open": layout, "groups_by_prefix": prefix_rows,
            "top_level_key_coefficient_bytes": 2 * n * (len(q) + len(moduli)) * len(layout) * 8,
            "largest_group_log2": math.log2(max(digits)),
            "coefficient_error_weight_sum_qg_over_p": sum(digits) / math.prod(moduli),
        })
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--aux", type=int, nargs=2, required=True)
    args = parser.parse_args()
    benchmark = json.loads(args.reference.read_text())
    output = compare(benchmark, args.aux)
    output["exact_toy"] = validate_exact()
    assert greedy((7, 5, 3), 38) == [(0, 2), (2, 3)]
    output["aggregate_noise_counterexample"] = {"greedy_products": [35, 3], "alternative_products": [7, 15]}
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
