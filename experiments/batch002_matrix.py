"""Exact quotient-ring and cache identities for the matrix attention batch."""

import json
from math import gcd

MODULUS = 65537
WIDTH = 8
CAPACITY = 8


def matmul(left, right, q):
    if not left or not right or len(left[0]) != len(right):
        raise ValueError("incompatible nonempty matrix shapes")
    return [[sum(a * b for a, b in zip(row, column)) % q for column in zip(*right)] for row in left]


def transpose(rows):
    return [list(column) for column in zip(*rows)]


def quotient_mul(left, right, q, twist):
    """A full reduced product modulo Z^degree - twist, written in monomials."""
    degree = len(left)
    if not degree or len(right) != degree:
        raise ValueError("expected equal positive degrees")
    out = [0] * degree
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            wraps, index = divmod(i + j, degree)
            out[index] = (out[index] + a * b * pow(twist, wraps, q)) % q
    return out


def reciprocal(coefficients, q, twist):
    """The Laurent expression in Z^-1, reduced to the original quotient basis."""
    inverse = pow(twist, -1, q)
    return [coefficients[0], *((x * inverse) % q for x in reversed(coefficients[1:]))]


def coefficient_contract(left, right_rows, q, twist):
    return [
        [quotient_mul(row, reciprocal(right, q, twist), q, twist)[0] for right in right_rows]
        for row in left
    ]


def fixture():
    # Integer numerators of the Go fixture's dyadic inputs, with denominator 16.
    queries = [[(5 * r + 3 * k + r * k) % 19 - 9 for k in range(WIDTH)] for r in range(4)]
    keys = [[(7 * j + 2 * k + j * k) % 17 - 8 for k in range(WIDTH)] for j in range(CAPACITY)]
    values = [[(3 * j + 5 * k + j * k) % 23 - 11 for k in range(WIDTH)] for j in range(CAPACITY)]
    return queries, keys, values


def update_summary(previous, key, value, q):
    return [[(old + key[i] * value[j]) % q for j, old in enumerate(row)] for i, row in enumerate(previous)]


def attention_witnesses(q=MODULUS, twist=256):
    queries, all_keys, all_values = fixture()
    summary = matmul(transpose(all_keys[:6]), all_values[:6], q)
    observations = []
    for active in (6, 7, 8):
        if active > 6:
            summary = update_summary(summary, all_keys[active - 1], all_values[active - 1], q)
        keys = all_keys[:active] + [[0] * WIDTH for _ in range(CAPACITY - active)]
        values = all_values[:active] + [[0] * WIDTH for _ in range(CAPACITY - active)]
        for rows in (1, 4):
            query = queries[:rows]
            scores = coefficient_contract(query, keys, q, twist)
            output = coefficient_contract(scores, transpose(values), q, twist)
            observations.append({
                "query_rows": rows,
                "active_cache_rows": active,
                "scores": scores,
                "output": output,
                "score_matches_matrix": scores == matmul(query, transpose(keys), q),
                "output_matches_matrix": output == matmul(matmul(query, transpose(keys), q), values, q),
                "output_matches_summary": output == matmul(query, summary, q),
                "summary_matches_full_cache": summary == matmul(transpose(keys), values, q),
            })
    return observations


def block_selector(i, j):
    return [[int(row // 2 == i and col // 2 == j and row % 2 == col % 2) for col in range(4)] for row in range(4)]


def block(matrix, i, j):
    return [row[2 * j:2 * j + 2] for row in matrix[2 * i:2 * i + 2]]


def sandwich_witness(q=31):
    # The off-diagonal blocks of RL are the chosen noncommuting secrets.
    left = [[1, 0, 0, 1], [0, 1, 0, 0]]
    right = [[1, 0], [0, 1], [0, 0], [1, 0]]
    bridge = matmul(right, left, q)
    identity = [[int(i == j) for j in range(4)] for i in range(4)]

    def phase(x):
        return matmul(matmul(left, x, q), right, q)

    checks = []
    for i in range(2):
        for j in range(2):
            c, d = block_selector(0, i), block_selector(j, 0)
            checks.append({
                "bridge_block": [i, j],
                "required": matmul(phase(c), phase(d), q),
                "with_secret_bridge": phase(matmul(matmul(c, bridge, q), d, q)),
                "with_identity_bridge": phase(matmul(matmul(c, identity, q), d, q)),
                "extracted_block": block(bridge, i, j),
            })
    return {"modulus": q, "left_secret": [row[2:] for row in left], "right_secret": right[2:], "checks": checks}


def quotient_regressions(q=MODULUS, twist=256):
    a = [0, 1, 0, 0]
    b = [0, 1, 0, 0]
    wrong_unit = [0, 0, 0, 1]
    return {
        "expected": 1,
        "correct": quotient_mul(a, reciprocal(b, q, twist), q, twist)[0],
        "without_reciprocal": quotient_mul(a, b, q, twist)[0],
        "without_inverse_unit": quotient_mul(a, wrong_unit, q, twist)[0],
    }


def gl_costs(dimension, matrix_slots, q_limbs, key_total_limbs, gadget_digits, word_bytes=8):
    """Analytic payload units for square GL tiles with a Gaussian monomial basis."""
    base_integer_rank = 2 * dimension * matrix_slots
    extension_integer_rank = dimension * base_integer_rank
    small_key_bytes = 2 * gadget_digits * base_integer_rank * key_total_limbs * word_bytes
    big_key_bytes = dimension * small_key_bytes
    return {
        "base_integer_rank": base_integer_rank,
        "extension_integer_rank": extension_integer_rank,
        "square_tile_payload_slots": dimension * dimension * matrix_slots,
        "cache_pair_coefficient_bytes_per_tile": 4 * extension_integer_rank * q_limbs * word_bytes,
        "direct_two_key_bytes": 2 * big_key_bytes,
        "trace_factored_key_bytes": big_key_bytes + small_key_bytes,
        "direct_predicted_extended_switches_per_cc_tile": 2,
        "trace_factored_extended_switches_per_cc_tile": 2,
        "trace_factored_small_switches_per_cc_tile": 1,
        "coefficient_matrix_products_per_cc_tile_per_modulus": 4 * matrix_slots,
    }


def analytic_shapes():
    # The illustrative GL limb counts are explicit and have no security estimate.
    full = gl_costs(16, 256, 3, 4, 1)
    long = gl_costs(128, 16, 3, 4, 1)
    long_context = 4096
    head_width = 128
    ckks_slots = 16384
    ckks_query_positions_per_tile = ckks_slots // head_width
    return {
        "fixed_gl_tile_illustration": full,
        "matrix_slot_occupancy_one_request": {
            "cache": [CAPACITY * WIDTH, full["square_tile_payload_slots"]],
            "prefill_queries": [4 * WIDTH, full["square_tile_payload_slots"]],
            "decode_query": [WIDTH, full["square_tile_payload_slots"]],
        },
        "single_head_long_context_illustration": {
            "context": long_context,
            "head_width": head_width,
            "ckks_slots": ckks_slots,
            "ckks_context_tiles_one_query": long_context // ckks_query_positions_per_tile,
            "ckks_whole_prefill_query_context_product_tiles_lower_bound": long_context**2 // ckks_query_positions_per_tile,
            "gl_context_tiles_one_query": long_context // 128,
            "gl_one_query_row_utilization_per_active_matrix": [1, 128],
            "gl_tile": long,
            "raw_summary_state_entries": head_width**2,
            "raw_cache_state_entries": 2 * long_context * head_width,
        },
    }


def report():
    assert gcd(MODULUS, 256) == 1
    return {
        "modulus": MODULUS,
        "twist": 256,
        "twist_square_mod_modulus": 256**2 % MODULUS,
        "input_denominator": 16,
        "observations": attention_witnesses(),
        "quotient_regressions": quotient_regressions(),
        "sandwich": sandwich_witness(),
        "same_summary_different_scores": {
            "query": [[1]], "cache_a_K": [[1]], "cache_a_V": [[2]],
            "cache_b_K": [[2]], "cache_b_V": [[1]], "summary": [[2]], "scores": [[[1]], [[2]]],
        },
        "analytic_shapes": analytic_shapes(),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
