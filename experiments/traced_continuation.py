"""Exact reciprocal projection plus a small wire/work screen for Batch 045."""

import json
from random import Random


def add(left, right, q):
    return [(x + y) % q for x, y in zip(left, right, strict=True)]


def mul(left, right, q):
    n = len(left)
    out = [0] * n
    for i, x in enumerate(left):
        for j, y in enumerate(right):
            exponent = i + j
            out[exponent % n] += (-1 if exponent >= n else 1) * x * y
    return [x % q for x in out]


def tensor(left, right, q):
    out = [[0] * len(left[0]) for _ in range(len(left) + len(right) - 1)]
    for j, a in enumerate(left):
        for k, b in enumerate(right):
            out[j + k] = add(out[j + k], mul(a, b, q), q)
    return out


def phase(coefficients, secret, q):
    out = [0] * len(secret)
    for poly in reversed(coefficients):
        out = add(mul(out, secret, q), poly, q)
    return out


def extend(rows, reciprocal, q):
    m, n = len(rows), len(rows[0])
    out = [0] * (n * m)
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            exponent = (j * m + (-i if reciprocal else i)) % (2 * n * m)
            out[exponent % (n * m)] += (-1 if exponent >= n * m else 1) * value
    return [x % q for x in out]


def exact_replay():
    n, m, q = 8, 4, 257
    rng = Random(5793)

    def uniform():
        return [rng.randrange(q) for _ in range(n)]

    for _ in range(48):
        secret = [rng.choice((-1, 0, 1)) for _ in range(n)]
        rows, linear, quadratic, realized = [], [], [], []
        for _ in range(m):
            message, mask = uniform(), uniform()
            error = [rng.randint(-3, 3) for _ in range(n)]
            actual = add(message, error, q)
            body = add(actual, [-w for w in mul(mask, secret, q)], q)
            rows.append([body, mask])
            linear.append(uniform())
            quadratic.append(uniform())
            realized.append(actual)

        left = [extend([c[i] for c in rows], False, q) for i in range(2)]
        right = [extend([mul(c[i], e, q) for c, e in zip(rows, quadratic, strict=True)], True, q)
                 for i in range(2)]
        projected = [p[::m] for p in tensor(left, right, q)]
        direct = [[0] * n for _ in range(3)]
        for c, e in zip(rows, quadratic, strict=True):
            terms = tensor(c, [mul(p, e, q) for p in c], q)
            direct = [add(a, b, q) for a, b in zip(direct, terms, strict=True)]
        if projected != direct:
            raise ValueError("reciprocal extension projection differs from direct contraction")

        bias, clear = uniform(), [0] * n
        projected[0] = add(projected[0], bias, q)
        clear = add(clear, bias, q)
        for c, actual, l, e in zip(rows, realized, linear, quadratic, strict=True):
            for i in range(2):
                projected[i] = add(projected[i], mul(c[i], l, q), q)
            clear = add(clear, add(mul(l, actual, q), mul(e, mul(actual, actual, q), q), q), q)
        if phase(projected, secret, q) != clear:
            raise ValueError("projection lost the realized phase, including errors")
        if phase(tensor(projected, projected, q), secret, q) != mul(clear, clear, q):
            raise ValueError("the second square does not preserve the clean phase")

    # Choosing s=X and a=X^(m-1) in the extended ring gives X^m=Y.
    # Projecting each operand separately instead gives two zeros.
    full_secret, full_mask = [0] * (n * m), [0] * (n * m)
    full_secret[1] = 1
    full_mask[m - 1] = 1
    actual = mul(full_secret, full_mask, q)[::m]
    separate = mul(full_secret[::m], full_mask[::m], q)
    if actual[1] != 1 or any(separate):
        raise ValueError("full-secret failure witness changed")
    return {"base_degree": n, "extension_width": m, "q": q, "seed": 5793, "case_count": 48,
            "full_secret_witness": {"secret_power_of_x": 1, "mask_power_of_x": m - 1,
                                    "actual_projected_phase": actual, "project_then_multiply": separate}}


def deployment_screen():
    degree, features, limbs = 4096, 64, 2
    wire = 2 * degree * limbs * 8
    grid = []
    for queries in (1, 16, 32, 128, 256, 1024, 2048):
        # Input-only lower bounds. An extension row is an independently
        # masked base ciphertext; only the CKKS slot capacity differs.
        divisor = degree // 2
        input_slots = (features * queries + divisor - 1) // divisor
        ci_slots = (features * queries + degree - 1) // degree
        for rows in (1, 2, 4, 8, 16, 64):
            shards_per_row = ((features // rows) * queries + divisor - 1) // divisor
            grid.append({"queries": queries, "base_rows_per_shard": rows, "packed_shards_per_row": shards_per_row,
                         "input_payload_bytes": wire * rows * shards_per_row,
                         "standard_slot_capacity_lower_bound_input_bytes": input_slots * wire,
                         "real_ci_capacity_lower_bound_input_bytes": ci_slots * wire,
                         "extra_base_ring_scalar_rows_per_shard": (rows - 1) * degree})
    return {"base_degree": degree, "features": features, "limbs": limbs, "one_degree_one_ciphertext_bytes": wire,
            "scope": "input coefficient payload only; excludes codec overhead, class-output layout, RNS profile matching, and keys",
            "comparisons": grid}


if __name__ == "__main__":
    print(json.dumps({"exact": exact_replay(), "screen": deployment_screen()}, indent=2, sort_keys=True))
