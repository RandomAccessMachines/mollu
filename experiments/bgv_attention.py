"""Integer bounds and the exact requantization obstacle for Batch 025."""

import json
from math import isqrt

from experiments.batch002_matrix import CAPACITY, WIDTH, fixture

DEGREE = 8192
Q_BOUND, K_BOUND, V_BOUND = 9, 8, 11
SCORE_BOUND = WIDTH * Q_BOUND * K_BOUND
VALUE_BOUND = CAPACITY * SCORE_BOUND * V_BOUND


def is_prime(n):
    return n >= 2 and all(n % d for d in range(2, isqrt(n) + 1))


def batching_modulus():
    stride = 2 * DEGREE
    n = 1 + stride * ((2 * VALUE_BOUND - 1) // stride + 1)
    while not is_prime(n):
        n += stride
    return n


def exact_contractions(queries, keys, values):
    scores = [[sum(x * y for x, y in zip(row, k, strict=True)) for k in keys] for row in queries]
    output = [[sum(s * value[i] for s, value in zip(row, values, strict=True))
               for i in range(WIDTH)] for row in scores]
    return scores, output


def centered(x, modulus):
    return (x + modulus // 2) % modulus - modulus // 2


def floor_difference(start, modulus):
    values = [x // 2 for x in range(start, start + 256)]
    for _ in range(255):
        values = [(b - a) % modulus for a, b in zip(values, values[1:])]
    return values[0]


def report():
    modulus = batching_modulus()
    queries, keys, values = fixture()
    observed = []
    for rows in (1, 4):
        for active in range(6, CAPACITY + 1):
            scores, output = exact_contractions(queries[:rows], keys[:active], values[:active])
            if any(centered(x, modulus) != x for matrix in (scores, output) for row in matrix for x in row):
                raise ValueError("fixture does not fit the signed plaintext domain")
            observed.append({
                "query_rows": rows,
                "active_cache_rows": active,
                "score_numerator_max": max(abs(x) for row in scores for x in row),
                "value_numerator_max": max(abs(x) for row in output for x in row),
            })
    scores, output = exact_contractions(
        [[Q_BOUND] * WIDTH], [[K_BOUND] * WIDTH for _ in range(CAPACITY)],
        [[V_BOUND] * WIDTH for _ in range(CAPACITY)],
    )
    if scores[0][0] != SCORE_BOUND or output[0][0] != VALUE_BOUND:
        raise ValueError("bound not attained by the stated witness")
    differences = {start: floor_difference(start, modulus) for start in (-128, 0)}
    if not all(value == pow(-2, 253, modulus) and value != 0 for value in differences.values()):
        raise ValueError("finite-difference computation mismatch")
    return {
        "ring_degree": DEGREE,
        "batching_modulus": modulus,
        "input_denominator": 16,
        "score_denominator": 256,
        "value_denominator": 4096,
        "score_numerator_bound": SCORE_BOUND,
        "value_numerator_bound": VALUE_BOUND,
        "saturated_output_mod_65537": centered(VALUE_BOUND, 65537),
        "fixture_output_numerator_maxima": observed,
        "single_word_floor_polynomial_degree_lower": 255,
        "single_word_floor_multiplication_depth_lower": 8,
        "floor_255th_difference_mod_t_by_origin": differences,
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
