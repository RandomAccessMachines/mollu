"""Exact CPU references for public schedules and the toy shared-mask refutation."""

import argparse
import itertools
import json
from fractions import Fraction
from pathlib import Path


def apply_diagonals(diagonals, vector, modulus):
    n = len(vector)
    return [
        sum(mask[i] * vector[(i + k) % n] for k, mask in diagonals.items()) % modulus
        for i in range(n)
    ]


def compose_diagonals(a, t, n, modulus):
    product = {}
    for u, left in a.items():
        for v, right in t.items():
            out = product.setdefault((u + v) % n, [0] * n)
            for i in range(n):
                out[i] = (out[i] + left[i] * right[(i + u) % n]) % modulus
    return {k: mask for k, mask in product.items() if any(mask)}


def split(k, n, width, shift):
    baby = k % width
    return (baby + shift) % n, (k - baby - shift) % n


def grouped_apply(diagonals, vector, modulus, width, shift):
    n = len(vector)
    babies = {}
    groups = {}
    for k, mask in diagonals.items():
        baby, giant = split(k, n, width, shift)
        if baby not in babies:
            babies[baby] = vector[baby:] + vector[:baby]
        subtotal = groups.setdefault(giant, [0] * n)
        for i in range(n):
            subtotal[i] += mask[(i - giant) % n] * babies[baby][i]
    return [sum(subtotal[(i + g) % n] for g, subtotal in groups.items()) % modulus for i in range(n)]


def rotation_minimizing_shifts(baby, giant, n):
    negative_baby = {(-b) % n for b in baby}
    return (negative_baby & giant) or (negative_baby | giant) or {0}


def fresh_key_counts(baby, giant, n, known, shifts):
    """Accumulate cache hits and duplicate outside-cache keys for the requested shifts."""
    counts = dict.fromkeys(shifts, len(baby) + len(giant))
    for b, key in itertools.product(baby, known):
        shift = (key - b) % n
        if shift in counts:
            counts[shift] -= 1
    for g, key in itertools.product(giant, known):
        shift = (g - key) % n
        if shift in counts:
            counts[shift] -= 1
    divisor = min(2, n)
    for b, g in itertools.product(baby, giant):
        difference = (g - b) % n
        if difference % divisor == 0:
            root = difference // divisor
            for j in range(divisor):
                shift = root + j * (n // divisor)
                if shift in counts and (b + shift) % n not in known:
                    counts[shift] -= 1
    return counts


def best_schedule(offsets, n, cached_keys, rebase):
    """Search canonical power-of-two widths with a common cyclic translation."""
    if n < 1 or n & (n - 1):
        raise ValueError("expected a positive power-of-two slot count")
    offsets = {k % n for k in offsets}
    known = {k % n for k in cached_keys} | {0}

    def width_scores(width):
        pairs = {split(k, n, width, 0) for k in offsets}
        baby = {b for b, _ in pairs}
        giant = {g for _, g in pairs}
        shifts = rotation_minimizing_shifts(baby, giant, n) if rebase else {0}
        for shift, fresh in fresh_key_counts(baby, giant, n, known, shifts).items():
            rotations = len(baby) + len(giant) - ((-shift) % n in baby) - (shift in giant)
            yield rotations, fresh, width, shift

    return min(score for exponent in range(n.bit_length()) for score in width_scores(1 << exponent))


def phase_row(mask, secret, power, target, error, q):
    product = negacyclic2(mask, secret)
    return tuple((-p + power * t + e) % q for p, t, e in zip(product, target, error))


def negacyclic2(left, right):
    a, b = left
    c, d = right
    return a * c - b * d, a * d + b * c


def centered(q, value):
    return (value + q // 2) % q - q // 2


def recover_square(q, base, row0, row1):
    step = base - 1
    return tuple((centered(q, b - a) + step // 2) // step for a, b in zip(row0, row1))


def shared_mask_audit():
    q, base = 31, 7
    mask = (5, 3)
    small = tuple(itertools.product(range(-1, 2), repeat=2))
    profiles = {negacyclic2(s, s) for s in small}
    accepted = set()
    cases = 0
    for s, e0, e1 in itertools.product(small, repeat=3):
        t = negacyclic2(s, s)
        row0 = phase_row(mask, s, 1, t, e0, q)
        row1 = phase_row(mask, s, base, t, e1, q)
        if recover_square(q, base, row0, row1) != t:
            raise AssertionError((s, e0, e1, row0, row1))
        accepted.add(tuple((b - a) % q for a, b in zip(row0, row1)))
        cases += 1

    s, e0, e1 = (1, -1), (1, -1), (-1, 1)
    t = negacyclic2(s, s)
    row0 = phase_row(mask, s, 1, t, e0, q)
    row1 = phase_row(mask, s, base, t, e1, q)
    false_sign = phase_row(mask, (-1, 1), 1, t, (0, 0), q)
    false_residual = [centered(q, a - b) for a, b in zip(row0, false_sign)]
    balanced_success = Fraction(1, 2) + Fraction(sum(negacyclic2(s, s) != (0, 0) for s in small), 2 * len(small))
    return {
        "modulus": q,
        "base": base,
        "cases": cases,
        "square_profiles": len(profiles),
        "uniform_difference_acceptance": str(Fraction(len(accepted), q**2)),
        "balanced_zero_vs_square_success": str(balanced_success),
        "witness": {
            "row0": [centered(q, c) for c in row0],
            "row1": [centered(q, c) for c in row1],
            "recovered_square": list(recover_square(q, base, row0, row1)),
            "opposite_root_error": false_residual,
        },
    }


def fusion_fixture():
    n, q = 16, 31
    offsets_a = [5, 6, 9, 10]
    a = {k: [(1 + ((i + k) % 7)) for i in range(n)] for k in offsets_a}
    t = {k: [(2 + ((3 * i + k) % 9)) for i in range(n)] for k in (0, 4)}
    vector = [(i * i + 3 * i + 4) % q for i in range(n)]
    return n, q, a, t, vector


def exact_report():
    n, q, a, t, vector = fusion_fixture()
    cached_keys = {1, 5, 9}
    origin = best_schedule(a, n, cached_keys, rebase=False)
    rebased = best_schedule(a, n, cached_keys, rebase=True)
    return {
        "fused_vector": apply_diagonals(compose_diagonals(a, t, n, q), vector, q),
        "rebased_vector": grouped_apply(a, vector, q, width=rebased[2], shift=rebased[3]),
        "canonical_schedule": list(origin),
        "rebased_schedule": list(rebased),
        "mask_reuse": shared_mask_audit(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", type=Path, help="compare executable Lean fixture outputs")
    args = parser.parse_args()
    report = exact_report()
    if args.lean:
        lean = json.loads(args.lean.read_text())
        for field in ("fused_vector", "rebased_vector"):
            if report[field] != lean[field]:
                raise SystemExit(f"Lean/Python mismatch for {field}")
        report["lean_precision_costs"] = lean["precision_costs"]
        report["lean_matrix_contraction"] = lean["matrix_contraction"]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
