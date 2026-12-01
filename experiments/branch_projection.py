"""Exact quadratic branch projection and coefficient energy experiments."""

from collections import Counter
from itertools import product
import json
import math
import random

from experiments.foundations import (
    add,
    centered,
    decrypt_phase,
    encrypt_phase,
    join,
    multiply,
)


def prime_roots(degree, prime):
    """Square roots of Y, given a power-of-two degree and an NTT prime."""
    step = next(a for a in range(2, prime) if pow(a, 2 * degree, prime) == prime - 1)
    points = [pow(step, 4 * j + 2, prime) for j in range(degree)]
    lifts = [pow(step, 2 * j + 1, prime) for j in range(degree)]
    inverse_degree = pow(degree, -1, prime)
    interpolation = [
        [inverse_degree * pow(point, -k, prime) % prime for point in points]
        for k in range(degree)
    ]
    for signs in product((1, -1), repeat=degree):
        values = [sign * lift for sign, lift in zip(signs, lifts, strict=True)]
        yield tuple(
            sum(weight * value for weight, value in zip(row, values, strict=True)) % prime
            for row in interpolation
        )


def product_roots(degree, primes):
    """Combine the complete choices for each prime by coefficient CRT."""
    modulus = math.prod(primes)
    cofactors = [modulus // prime for prime in primes]
    selectors = [
        cofactor * pow(cofactor, -1, prime)
        for cofactor, prime in zip(cofactors, primes, strict=True)
    ]
    for choices in product(*(prime_roots(degree, prime) for prime in primes)):
        yield tuple(
            sum(selector * value for selector, value in zip(selectors, coeffs, strict=True))
            % modulus
            for coeffs in zip(*choices, strict=True)
        )


def square_coefficients_one(lift):
    """Compute the square's Y coefficient directly and by the Lean parity formula."""
    degree = len(lift)
    positive = sum(a * b for i, a in enumerate(lift) for j, b in enumerate(lift) if i + j == 1)
    negative = sum(
        a * b for i, a in enumerate(lift) for j, b in enumerate(lift) if i + j == degree + 1
    )
    direct = positive - negative
    even, odd = lift[::2], lift[1::2]
    parity = 2 * sum(
        value * odd[-i % len(odd)] * (1 if i == 0 else -1)
        for i, value in enumerate(even)
    )
    return direct, parity


def project(value, root, modulus):
    """Retained branch of a full negacyclic polynomial, in coefficient order."""
    return add(value[::2], multiply(root, value[1::2], modulus), modulus)


def automorphism(value, exponent, q):
    """Substitute X by X^exponent in the top negacyclic ring."""
    degree = len(value)
    result = [0] * degree
    for i, coeff in enumerate(value):
        target = i * exponent % (2 * degree)
        result[target % degree] = (coeff if target < degree else -coeff) % q
    return tuple(result)


def ciphertext_product(left, right, modulus):
    """Multiply affine pairs, keeping the three secret coefficients."""
    b, a = left
    d, c = right
    return (
        multiply(b, d, modulus),
        add(multiply(b, c, modulus), multiply(a, d, modulus), modulus),
        multiply(a, c, modulus),
    )


def affine_trials(root, modulus, rng, count):
    width = len(root) * 2
    for _ in range(count):
        secret = tuple(rng.choice((-1, 0, 1)) % modulus for _ in range(width))
        dst = project(secret, root, modulus)
        pairs = []
        projected = []
        for _ in range(2):
            message = tuple(rng.choice((-1, 0, 1)) % modulus for _ in range(width))
            error = tuple(rng.choice((-1, 0, 1)) % modulus for _ in range(width))
            phase = add(message, error, modulus)
            pair = encrypt_phase(phase, secret, modulus, rng)
            reduced = tuple(project(value, root, modulus) for value in pair)
            assert decrypt_phase(reduced, dst, modulus) == project(phase, root, modulus)
            pairs.append(pair)
            projected.append(reduced)

        raw = ciphertext_product(*pairs, modulus)
        converted = tuple(project(coeff, root, modulus) for coeff in raw)
        assert ciphertext_product(*projected, modulus) == converted
        b, a, c = converted
        square_key = multiply(dst, dst, modulus)
        linear_phase = multiply(a, dst, modulus)
        quadratic_phase = multiply(c, square_key, modulus)
        out = add(b, add(linear_phase, quadratic_phase, modulus), modulus)
        full_input_phases = [decrypt_phase(pair, secret, modulus) for pair in pairs]
        assert out == project(multiply(*full_input_phases, modulus), root, modulus)


def root_fixture(degree, primes):
    modulus = math.prod(primes)
    zero = (0,) * degree
    one = (1, *zero[1:])
    variable = (0, 1, *zero[2:])
    roots = tuple(product_roots(degree, primes))
    assert len(set(roots)) == len(roots) == 2 ** (degree * len(primes))
    top_order = 4 * degree
    assert pow(5, degree // 2, top_order) == 1 + 2 * degree
    nonidentity = [pow(5, k, top_order) for k in range(1, degree)]
    assert len(set(nonidentity)) == degree - 1 and 1 not in nonidentity

    data = []
    for root in roots:
        assert multiply(root, root, modulus) == variable
        lift = tuple(centered(c, modulus) for c in root)
        direct, parity = square_coefficients_one(lift)
        energy = sum(c * c for c in lift)
        assert direct == parity and (direct - 1) % modulus == 0
        assert energy >= modulus - 1

        collision = join(tuple(-c % modulus for c in root), one)
        assert project(join(zero, zero), root, modulus) == project(collision, root, modulus)
        assert project(collision, root, modulus) == zero
        for exponent in nonidentity:
            moved = automorphism(collision, exponent, modulus)
            assert project(moved, root, modulus) != zero
        opposite = project(collision, tuple(-c % modulus for c in root), modulus)
        assert opposite != zero
        inverse_two = pow(2, -1, modulus)
        assert tuple(c * inverse_two % modulus for c in opposite) == collision[::2]
        assert project(join(zero, one), root, modulus) == root
        data.append((energy, lift))

    best_energy, best = min(data)
    trials = 16
    affine_trials(tuple(c % modulus for c in best), modulus, random.Random(1210), trials)
    return {
        "degree": degree,
        "primes": primes,
        "modulus": modulus,
        "roots": len(roots),
        "minimum_coefficient_squared_l2": best_energy,
        "maximum_coefficient_squared_l2": max(energy for energy, _ in data),
        "squared_l2_lower_bound": modulus - 1,
        "minimum_coefficient_linf": min(max(abs(c) for c in lift) for _, lift in data),
        "minimum_energy_centered_root": best,
        "affine_and_product_trials": trials,
        "rotation_collision_checks": len(roots) * len(nonidentity),
    }


def alternative_domains():
    q = 5
    values = tuple(product(range(q), repeat=2))

    def map_branch(value):
        return sum(value) % q

    def split_product(a, b):
        a0, a1 = a
        b0, b1 = b
        return (a0 * b0 + a1 * b1) % q, (a0 * b1 + a1 * b0) % q

    for a, b in product(values, repeat=2):
        # Quadratic relation is X²=1 and the chosen modular root is 1.
        assert map_branch(split_product(a, b)) == map_branch(a) * map_branch(b) % q

    def projected_views(phase):
        source = (2, 1)
        views = Counter()
        for mask in values:
            masked = split_product(mask, source)
            body = tuple((p - term) % q for p, term in zip(phase, masked, strict=True))
            views[map_branch(body), map_branch(mask)] += 1
        return views

    zero_view = projected_views((0, 0))
    assert zero_view == projected_views((q - 1, 1))
    assert len(zero_view) == q and set(zero_view.values()) == {q}

    # The genuinely negacyclic smaller ring Z/5[Y]/(Y²+1) has no square root of Y.
    assert all(multiply(root, root, q) != (0, 1) for root in values)
    return {
        "split_scalar_modulus": q,
        "split_scalar_relation": "X^2=1",
        "split_scalar_root": 1,
        "split_scalar_products_checked": len(values) ** 2,
        "split_scalar_masks_per_phase": len(values),
        "split_scalar_identical_branch_views": len(zero_view),
        "nonsplit_negacyclic_degree": 2,
        "nonsplit_modulus": q,
        "nonsplit_root_candidates_checked": len(values),
    }


def main():
    profiles = [(2, (17,)), (4, (17,)), (8, (97,)), (8, (65537,)), (4, (97, 257))]
    print(json.dumps({
        "exact_arithmetic": [root_fixture(degree, primes) for degree, primes in profiles],
        "alternative_domains": alternative_domains(),
        "evidence": "deterministic exhaustive modular roots and sampled affine phase identities",
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
