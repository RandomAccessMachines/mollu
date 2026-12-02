"""Exact parity oracles for one and two signed requantization steps."""

import json
import math
from itertools import product

from experiments.bgv_attention import batching_modulus


WEIGHTS = (-8, -7, -3, 0, 2, 4, 5, 7)
COLUMNS = 512


def sign(x):
    return 1 if x % 2 == 0 else -1


def projection_column(j):
    if j == 0:
        return [-128 if weight < 0 else 127 for weight in WEIGHTS]
    if j == 1:
        return [127 if weight < 0 else -128 for weight in WEIGHTS]
    if j == 2:
        return [0] * len(WEIGHTS)
    return [(63*i + 101*j + i*j) % 256 - 128 for i in range(len(WEIGHTS))]


def phase_and_tag(column):
    pairs = list(zip(column, WEIGHTS, strict=True))
    return sum(x*w for x, w in pairs), math.prod(sign(x) if w % 2 else 1 for x, w in pairs)


def verify_fourth_root(modulus):
    root = next(r for r in range(2, modulus) if r*r % modulus == modulus-1)
    inv2, inv4 = pow(2, -1, modulus), pow(4, -1, modulus)
    inverse = pow(root, -1, modulus)

    def check(value, tag):
        parity = tag*tag % modulus
        half = (2*value - 1 + parity)*inv4 % modulus
        next_parity = tag*(1 + parity + inverse*(1-parity))*inv2 % modulus
        quarter = (2*half - 1 + next_parity)*inv4 % modulus
        if (half, next_parity, quarter) != (value//2 % modulus, sign(value//2) % modulus, value//4 % modulus):
            raise ValueError("fourth-root tag does not preserve two rounds")

    for value in range(-128, 128):
        check(value, pow(root, value, modulus))
    boundary = (-128, -127, 0, 126, 127)
    for x, y, w, v in product(boundary, boundary, range(-8, 8), range(-8, 8)):
        check(x*w + y*v, pow(root, x*w, modulus) * pow(root, y*v, modulus) % modulus)
    return root, len(boundary)**2 * 16**2


def report():
    modulus = batching_modulus()
    inverse = pow(4, -1, modulus)
    cases = [phase_and_tag(projection_column(j)) for j in range(COLUMNS)]
    for dot, tag in cases:
        if (2*dot-1+tag)*inverse % modulus != dot//2 % modulus:
            raise ValueError("parity projection differs from Euclidean floor")
    sequence = [x//2 for x in range(-64, 64)]
    for _ in range(127):
        sequence = [(b-a) % modulus for a, b in zip(sequence, sequence[1:])]
    if sequence != [pow(-2, 125, modulus)] or sequence[0] == 0:
        raise ValueError("two-round degree obstruction witness failed")
    root, checks = verify_fourth_root(modulus)
    return {
        "plaintext_modulus": modulus,
        "projection_outputs_checked": COLUMNS,
        "max_abs_released_integer": max(abs(dot//2) for dot, _ in cases),
        "initial_parity_tag": "one encrypted sign per feature",
        "two_rounds_with_constant_even_tag_finite_difference_mod_t": sequence[0],
        "two_rounds_with_one_initial_parity_polynomial_degree_lower": 127,
        "fourth_root": root,
        "fourth_root_byte_inputs_checked": 256,
        "fourth_root_weighted_boundary_cases": checks,
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
