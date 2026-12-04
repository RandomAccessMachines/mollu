"""Exact counterexamples for auxiliary lowering of a retained rescale remainder."""

import json


def lower(value, divisor):
    return (value + divisor // 2) // divisor


def center(value, modulus):
    return value - modulus * lower(value, modulus)


def add(left, right):
    return tuple(a + b for a, b in zip(left, right, strict=True))


def multiply(left, right):
    a, b = left
    c, d = right
    return a * c - b * d, a * d + b * c


def times(scalar, coeffs):
    return tuple(scalar * word for word in coeffs)


def phase(components):
    """Evaluate the fixture's components at s=X in Z[X]/(X²+1)."""
    value = (0, 0)
    for component in reversed(components):
        value = add(multiply(value, (0, 1)), component)
    assert value[1] == 0
    return value[0]


def map_words(fn, polys):
    return tuple(tuple(fn(word) for word in row) for row in polys)


def ring_witness(modulus, v, lift_product):
    divisor = 5
    r = ((1, 0), (0, 0))
    u = tuple(add(times(divisor, a), b) for a, b in zip(v, r, strict=True))
    assert u == map_words(lambda word: center(word, modulus * divisor), u)
    assert v == map_words(lambda word: lower(word, divisor), u)
    assert r == map_words(lambda word: center(word, divisor), u)
    assert center(phase(u), modulus * divisor) == -4
    assert center(phase(v), modulus) == -1 and phase(r) == 1

    w = tuple(times(4, row) for row in v)  # The retained remainder is the constant one.
    if lift_product:
        w = map_words(lambda word: center(word, modulus), w)
    assert w == map_words(lambda word: center(word, modulus * divisor), w)
    lowered = map_words(lambda word: lower(word, divisor), w)
    result = center(phase(lowered), modulus)
    intended = lower(4 * center(phase(v), modulus) * phase(r), divisor)

    # At scale d*S^2 with S=1, the undivided first-order numerator agrees
    # even when the selected product and phase lifts differ.
    numerator = center(divisor * (2 * phase(v) ** 2 - 1) + phase(w), modulus)
    assert numerator == 1 and intended == -1
    return {
        "u": u,
        "v": v,
        "r": r,
        "lifted_product": w,
        "phase_lift": phase(w),
        "rounded_correction": result,
        "intended": intended,
        "full_numerator": numerator,
    }


def replay():
    divisor, auxiliary = 5, 13
    u = 11
    w = 4 * lower(u, divisor) * center(u, divisor)
    payload = auxiliary // divisor
    intended, observed = lower(w, divisor), lower(payload * w, auxiliary)
    assert (w, intended, observed) == (8, 2, 1)

    examples = {}
    for k in range(1, 33):
        m = 40 * k + 1
        factors = ring_witness(m, ((20 * k, 0), (0, -20 * k)), False)
        product = ring_witness(m, ((5 * k, 0), (0, 5 * k + 1)), True)
        assert factors["rounded_correction"] == -1 - 8 * k
        assert product["rounded_correction"] == -1 + 8 * k
        if k == 1:
            examples = {
                "m": m,
                "lift_factors_before_product": factors,
                "lift_product_after_reduction": product,
            }
    return {
        "floor_payload": {
            "d": divisor,
            "P": auxiliary,
            "W": w,
            "d_times_payload_minus_P": divisor * payload - auxiliary,
            "intended": intended,
            "observed": observed,
        },
        "centered_ring_witnesses": examples,
        "moduli_checked": 32,
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, allow_nan=False))
