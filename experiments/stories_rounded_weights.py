"""Exact finite range and error for rounding the prepared value operands."""

import argparse
from fractions import Fraction
from itertools import combinations, product
import json
from math import isqrt
from pathlib import Path

from experiments.stories_categorical_cubic import B102, archived, emit, folded_words
from experiments.stories_field_bridge import VALUES, digest
from experiments.stories_modular_value import B106, CHECKPOINT_HASH, exact_expected
from experiments.stories_prepared_cubic import row_at_address


DENOMINATOR = 1 << 57
GATE = Fraction(1, 2000)
RADIUS = 10
HEADS = 8
FEATURES = 64
NARROW_CAP = 29_041


def nearest_even(numerator, divisor):
    q, r = divmod(numerator, divisor)
    return q + (2 * r > divisor or (2 * r == divisor and q % 2 == 1))


def dot(left, right):
    return sum(x * y for x, y in zip(left, right, strict=True))


def input_profiles():
    b102 = archived(B102)
    base = json.loads(b102.read_bytes())
    table = folded_words(base)
    value = json.loads(VALUES.read_bytes())
    fixtures = {
        "b102_sha256": digest(b102),
        "b106_sha256": digest(B106),
        "checkpoint_sha256": CHECKPOINT_HASH,
    }
    if (
        value["schema"] != "mollu/b109/modular-value-fixture/v1"
        or any(value[k] != h for k, h in fixtures.items())
        or (value["gap_frac"], value["value_frac"]) != (9, 13)
        or len(value["cases"]) != 2
    ):
        raise ValueError("incompatible modular fixture")
    inputs = {p["label"]: p["gap_word"] for p in base["probes"]}
    tokens = {tuple(p["tokens"]): p["probes"] for p in base["model_pairs"]}
    cases = []
    seen = set()
    if len(tokens) != 9:
        raise ValueError("incomplete held-out roster")
    for block in value["cases"]:
        if len(block) != len(tokens) or {tuple(p["tokens"]) for p in block} != set(
            tokens
        ):
            raise ValueError("missing archived token pairs")
        for p in block:
            token_ids = tuple(p["tokens"])
            words = [inputs[k] for k in tokens[token_ids]]
            row_choices = [
                sorted(
                    {
                        tuple(row_at_address(table, (w >> 35) + d))
                        for d in range(-RADIUS, RADIUS + 1)
                    }
                )
                for w in words
            ]
            if (
                p["gaps"] != [nearest_even(w, 1 << 31) for w in words]
                or len(words) != HEADS
                or len(p["u"]) != HEADS
                or len(p["v"]) != HEADS
                or len(p["real_target"]) != FEATURES
                or any(len(a) != FEATURES for side in (p["u"], p["v"]) for a in side)
                or any(
                    tuple(q) not in rows
                    for q, rows in zip(p["coefficients"], row_choices, strict=True)
                )
            ):
                raise ValueError("malformed head domain or detached right operands")
            selection = ("tokens", "gaps", "u", "v", "real_target")
            identity = json.dumps({k: p[k] for k in selection}, sort_keys=True)
            if identity in seen:
                continue
            seen.add(identity)
            factors = [[g**k << (9 * (3 - k)) for k in range(4)] for g in p["gaps"]]
            weights = [
                [
                    [(p["u"][h][f] - p["v"][h][f]) * a for a in factors[h]]
                    for h in range(HEADS)
                ]
                for f in range(FEATURES)
            ]
            means = [
                sum(p["u"][h][f] + p["v"][h][f] for h in range(HEADS)) << 43
                for f in range(FEATURES)
            ]
            exact = [
                m + sum(dot(a, w) for a, w in zip(p["coefficients"], b, strict=True))
                for m, b in zip(means, weights, strict=True)
            ]
            if exact != exact_expected(p, 9):
                raise ValueError(
                    "unrounded weights disagree with the executable baseline"
                )
            target = tuple(Fraction(x) for x in p["real_target"])
            cases.append((token_ids, row_choices, weights, means, target))
    return table, cases, {**fixtures, "values_sha256": digest(VALUES)}


def ranges(cases, shift):
    divisor = 1 << shift
    unit = DENOMINATOR // divisor
    lowest, highest = 0, 0
    error, rounding = Fraction(0), 0
    witness = None
    for tokens, row_choices, weights, means, target in cases:
        for f, (original, mean, ref) in enumerate(
            zip(weights, means, target, strict=True)
        ):
            lo = hi = mean // divisor
            rlo = rhi = 0
            for rows, w in zip(row_choices, original, strict=True):
                rounded = [nearest_even(x, divisor) for x in w]
                remainder = [divisor * v - x for v, x in zip(rounded, w, strict=True)]
                a = [dot(row, rounded) for row in rows]
                e = [dot(row, remainder) for row in rows]
                lo += min(a)
                hi += max(a)
                rlo += min(e)
                rhi += max(e)
            lowest = min(lowest, lo)
            highest = max(highest, hi)
            rounding = max(rounding, abs(rlo), abs(rhi))
            for x in (lo, hi):
                e = abs(Fraction(x, unit) - ref)
                if e > error:
                    error = e
                    witness = [tokens, f, x]
    required = 2 * max(-lowest, highest) + 1
    return {
        "shift": shift,
        "denominator": unit,
        "numerator_range": [lowest, highest],
        "required_centered_crt_product": required,
        "max_extra_rounding_error": str(Fraction(rounding, DENOMINATOR)),
        "max_error_against_binary64": str(error),
        "peak_error_witness": witness,
        "passes_finite_accuracy_gate": error <= GATE,
    }


def prime(n):
    return n >= 2 and all(n % k for k in range(2, isqrt(n) + 1))


def paired_cover(required):
    primes = []
    n = 17
    while (
        len(primes) < 4 or primes[-4] * primes[-3] * primes[-2] * primes[-1] < required
    ):
        if prime(n):
            primes.append(n)
        n += 16
    upper = max(primes[-4] * primes[-1], primes[-3] * primes[-2])
    primes = [p for p in range(17, upper // 17 + 1, 16) if prime(p)]
    pairs = [(p * q, p, q) for p, q in combinations(primes, 2) if p * q <= upper]
    best = min(
        (max(a, b), a * b, (p, q), (r, s))
        for (a, p, q), (b, r, s) in combinations(pairs, 2)
        if a * b >= required and len({p, q, r, s}) == 4
    )
    return {
        "smallest_possible_maximum_bundle": best[0],
        "covering_product": best[1],
        "pairs": best[2:],
        "maximum_certified_candidate_search_cap": upper,
        "within_batch_128_product_cap": best[0] <= NARROW_CAP,
    }


def check_witness(path):
    source = archived(B102)
    witness = json.loads(path.read_bytes())
    if (
        witness["table_sha256"] != digest(source)
        or witness["checkpoint_sha256"] != CHECKPOINT_HASH
        or len(witness["heads"]) != HEADS
    ):
        raise ValueError("detached rounding witness")
    table = folded_words(json.loads(source.read_bytes()))
    shift = witness["shift"]
    divisor = 1 << shift
    mean = 0
    choices = []
    for g, nominal, u, v in witness["heads"]:
        mean += (u + v) << (43 - shift)
        weights = [
            nearest_even(((u - v) * g**k) << (9 * (3 - k)), divisor) for k in range(4)
        ]
        choices.append(
            [
                dot(row_at_address(table, b * 8), weights)
                for b in range((nominal - RADIUS) // 8, (nominal + RADIUS) // 8 + 1)
            ]
        )
    # Enumerate the complete one-feature box independently of the sum-of-extrema scanner.
    outputs = [mean + sum(terms) for terms in product(*choices)]
    hull = [min(outputs), max(outputs)]
    target = Fraction(float.fromhex(witness["target_binary64"]))
    peak = max(abs(Fraction(x, DENOMINATOR // divisor) - target) for x in hull)
    if (
        hull != witness["numerator_range"]
        or peak != Fraction(witness["max_error"])
        or peak <= GATE
    ):
        raise ValueError("held-out witness does not refute the finite gate")
    print(f"Shift {shift}, held-out exact error {peak} exceeds {GATE}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-witness", type=Path)
    args = parser.parse_args()
    if args.check_witness is not None:
        check_witness(args.check_witness)
        return
    table, cases, fixtures = input_profiles()
    norm = max(sum(map(abs, a)) for a in table.values())
    profiles = [ranges(cases, s) for s in range(44)]
    baseline = Fraction(profiles[0]["max_error_against_binary64"])
    for item in profiles:
        uniform = Fraction((1 << item["shift"]) * HEADS * norm, 2 * DENOMINATOR)
        if Fraction(item["max_extra_rounding_error"]) > uniform:
            raise ValueError("enumerated rounding error escaped triangle bound")
        item["triangle_rounding_bound"] = str(uniform)
        item["passes_composed_triangle_gate"] = baseline + uniform <= GATE
    best = min(
        (p for p in profiles if p["passes_finite_accuracy_gate"]),
        key=lambda p: (p["required_centered_crt_product"], p["shift"]),
    )
    emit(
        {
            "schema": "mollu/batch-129/rounded-value-weights/v1",
            "fixtures": fixtures,
            "distinct_preparation_cases": len(cases),
            "features": FEATURES,
            "maximum_address_displacement": RADIUS,
            "error_gate": str(GATE),
            "maximum_table_row_l1": norm,
            "selected_shift": best["shift"],
            "largest_triangle_bound_shift": max(
                p["shift"] for p in profiles if p["passes_composed_triangle_gate"]
            ),
            "two_bundle_cover": paired_cover(best["required_centered_crt_product"]),
            "profiles": profiles,
        }
    )


if __name__ == "__main__":
    main()
