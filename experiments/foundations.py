"""Exact finite experiments for the quadratic-ring head transition."""

import argparse
import json
import random
import statistics
import time
from pathlib import Path


def add(left, right, q):
    return tuple((a + b) % q for a, b in zip(left, right, strict=True))


def sub(left, right, q):
    return tuple((a - b) % q for a, b in zip(left, right, strict=True))


def multiply(left, right, q):
    n = len(left)
    result = [0] * n
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            k = i + j
            if k < n:
                result[k] += a * b
            else:
                result[k - n] -= a * b
    return tuple(value % q for value in result)


def shift(poly, q):
    """Multiply by Y in the smaller negacyclic ring."""
    return tuple(value % q for value in (-poly[-1], *poly[:-1]))


def join(even, odd):
    return tuple(x for pair in zip(even, odd, strict=True) for x in pair)


def tower_multiply(left, right, q):
    le, lo = left[::2], left[1::2]
    re, ro = right[::2], right[1::2]
    ee, oo = multiply(le, re, q), multiply(lo, ro, q)
    cross = multiply(add(le, lo, q), add(re, ro, q), q)
    return join(add(ee, shift(oo, q), q), sub(sub(cross, ee, q), oo, q))


def centered(value, q):
    return (value + q // 2) % q - q // 2


def balanced_digits(poly, base, length, q):
    if base < 3 or base % 2 == 0 or length < 1 or q < 3 or q % 2 == 0:
        raise ValueError("expected odd modulus, odd gadget base, and positive length")
    half = base // 2
    remaining = [centered(value, q) for value in poly]
    digits = []
    for _ in range(length):
        digit = tuple((value + half) % base - half for value in remaining)
        digits.append(digit)
        remaining = [(value - d) // base for value, d in zip(remaining, digit, strict=True)]
    if any(remaining):
        raise ValueError("gadget does not cover the centered modulus")
    return tuple(digits)


def encrypt_phase(phase, key, q, rng):
    mask = tuple(rng.randrange(q) for _ in key)
    return sub(phase, multiply(mask, key, q), q), mask


def decrypt_phase(ciphertext, key, q):
    body, mask = ciphertext
    return add(body, multiply(mask, key, q), q)


def projected_switch(ciphertext, rows, q, base):
    """Rows[i][j] is an affine encryption of base^j times secret limb i."""
    body, mask = ciphertext
    length = len(rows[0])
    out_body, out_mask = body[::2], (0,) * (len(body) // 2)
    # Shift the odd gadget digits after decomposition. The centered odd-base
    # expansion commutes with this signed permutation.
    head_digits = balanced_digits(mask[::2], base, length, q)
    odd_digits = balanced_digits(mask[1::2], base, length, q)
    shifted = tuple(shift(digit, q) for digit in odd_digits)
    for limbs, coordinate_rows in zip((head_digits, shifted), rows, strict=True):
        for digit, row in zip(limbs, coordinate_rows, strict=True):
            out_body = add(out_body, multiply(digit, row[0], q), q)
            out_mask = add(out_mask, multiply(digit, row[1], q), q)
    return out_body, out_mask


def full_switch(ciphertext, rows, q, base):
    """Same seeded/expanded virtual row material, with both limbs computed."""
    body, mask = ciphertext
    out_body, out_mask = body, (0,) * len(body)
    digits = balanced_digits(mask, base, len(rows[0]), q)
    for digit, (even, odd) in zip(digits, zip(*rows, strict=True), strict=True):
        out_body = add(out_body, tower_multiply(digit, join(even[0], odd[0]), q), q)
        out_mask = add(out_mask, tower_multiply(digit, join(even[1], odd[1]), q), q)
    return out_body, out_mask


def fixture(n, rng):
    p, q, base, length = 7, 65537, 5, 7
    src = tuple(rng.choice((-1, 0, 1)) for _ in range(2 * n))
    dst = tuple(rng.choice((-1, 0, 1)) for _ in range(n))
    message = tuple(rng.randrange(p) for _ in src)
    initial_error = tuple(rng.choice((-1, 0, 1)) for _ in src)
    phase = tuple((m + p * e) % q for m, e in zip(message, initial_error, strict=True))
    ciphertext = encrypt_phase(phase, src, q, rng)
    rows = []
    row_errors = []
    for limb in (src[::2], src[1::2]):
        sampled_rows = []
        sampled_errors = []
        for j in range(length):
            error = tuple(rng.choice((-1, 0, 1)) for _ in limb)
            row_phase = tuple((base**j * s + p * e) % q for s, e in zip(limb, error, strict=True))
            sampled_rows.append(encrypt_phase(row_phase, dst, q, rng))
            sampled_errors.append(error)
        rows.append(tuple(sampled_rows))
        row_errors.append(tuple(sampled_errors))

    head_mask = (ciphertext[1][::2], shift(ciphertext[1][1::2], q))
    phase_head = ciphertext[0][::2]
    error_head = initial_error[::2]
    for limb, key, errors in zip(head_mask, (src[::2], src[1::2]), row_errors, strict=True):
        phase_head = add(phase_head, multiply(limb, key, q), q)
        for digit, e in zip(balanced_digits(limb, base, length, q), errors, strict=True):
            error_head = add(error_head, multiply(digit, e, q), q)
    if phase_head != decrypt_phase(ciphertext, src, q)[::2]:
        raise AssertionError("module phase failed")
    expected = tuple((m + p * e) % q for m, e in zip(message[::2], error_head, strict=True))
    return ciphertext, rows, dst, message[::2], expected, q, p, base


def validate(n, count, seed):
    rng = random.Random(seed)
    samples = {"full": [], "head": []}
    max_error = 0
    for trial in range(count):
        ciphertext, rows, destination, message, expected, q, p, base = fixture(n, rng)
        runs = [("full", full_switch), ("head", projected_switch)]
        if trial % 2:
            runs.reverse()
        outputs = {}
        for label, operation in runs:
            start = time.perf_counter_ns()
            outputs[label] = operation(ciphertext, rows, q, base)
            samples[label].append(time.perf_counter_ns() - start)
        if outputs["head"] != tuple(poly[::2] for poly in outputs["full"]):
            raise AssertionError("the direct output differs from the retained full-switch limbs")
        phase = decrypt_phase(outputs["head"], destination, q)
        if phase != expected or tuple(centered(value, q) % p for value in phase) != message:
            raise AssertionError("key switching or bounded-noise decoding failed")
        max_error = max(max_error, *(abs((centered(v, q) - m) // p) for v, m in zip(phase, message)))
    return {
        "small_ring_degree": n,
        "coefficient_modulus": q,
        "plaintext_modulus": p,
        "gadget_base": base,
        "gadget_length": len(rows[0]),
        "trials": count,
        "seed": seed,
        "max_abs_output_noise": max_error,
        "noise_bound": 1 + 2 * n * len(rows[0]) * (base // 2),
        "small_ring_products": {"full_karatsuba": 6 * len(rows[0]), "head": 4 * len(rows[0])},
        "recursive_cpu_ns": samples,
        "median_ns": {label: statistics.median(series) for label, series in samples.items()},
    }


def independent_vector():
    # The shared Lean fixture uses a base field rather than a polynomial limb.
    q, y, b, a, s = 97, 6, (7, 11), (3, 5), (2, 4)
    return {
        "even_phase": (b[0] + a[0] * s[0] + y * a[1] * s[1]) % q,
        "odd_phase": (b[1] + a[0] * s[1] + a[1] * s[0]) % q,
        "identity_seam": 1,
        "required_seam": 4 * 3 % 31,
        "lost_even_cross_term": y,
    }


def centered_decode_polynomial(value, q, p):
    """Evaluate the clear reference for a prime-field centered-decoding circuit."""
    return sum(
        (centered(point, q) % p) * (1 - pow(value - point, q - 1, q))
        for point in range(q)
    ) % q


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--lean", type=Path, help="compare the independent formal small fixture")
    args.add_argument("--reference-only", action="store_true", help="emit only the exact fixture")
    parsed = args.parse_args()
    vector = independent_vector()
    if parsed.lean and json.loads(parsed.lean.read_text()) != vector:
        raise SystemExit("Lean and Python fixtures disagree")
    if parsed.reference_only:
        print(json.dumps(vector, indent=2))
        return
    print(json.dumps({
        "exact_vector": vector,
        "switch": validate(16, 24, 2702),
        "clear_decode_polynomial_q17_p3": [centered_decode_polynomial(x, 17, 3) for x in range(17)],
    }, indent=2))


if __name__ == "__main__":
    main()
