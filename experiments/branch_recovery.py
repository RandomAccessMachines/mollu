"""Exact tests for auxiliary branch recovery over composite moduli."""

from itertools import product
import json

from experiments.branch_projection import project, square_coefficients_one
from experiments.foundations import add, centered, join, multiply, sub


def branches(phase, root, q):
    """Both branch values of a full polynomial in coefficient order."""
    return project(phase, root, q), project(phase, tuple(-v for v in root), q)


def target_counts(phases, root, q):
    """Count the distinct target values at every observed retained value."""
    by_retained = {}
    for phase in phases:
        retained, opposite = branches(phase, root, q)
        by_retained.setdefault(retained, set()).add(opposite)
    return by_retained


def composite_fiber():
    q = 15
    retained = (3, 4)
    root = (1, 0)
    values = tuple(product(range(q), repeat=2))
    phases = [join(sub(retained, odd, q), odd) for odd in values]
    targets = target_counts(phases, root, q)
    assert set(targets) == {retained}
    assert targets[retained] == set(values)

    # With a nonunit 2u on the scalar ring, only its image is needed.
    nonunit_targets = {(3 - 2 * 3 * odd) % q for odd in range(q)}
    assert nonunit_targets == {0, 3, 6, 9, 12}
    return {
        "modulus": q,
        "counted_degree": 2,
        "retained_value": retained,
        "full_fiber_size": len(phases),
        "opposite_values": len(targets[retained]),
        "minimum_qary_coordinates": 2,
        "minimum_binary_bits": (len(values) - 1).bit_length(),
        "nonunit_scalar_opposite_values": sorted(nonunit_targets),
    }


def crossing():
    q = 17 * 41
    root = (56, -56)
    v0 = (0, 0)
    v1 = (1, 0)
    scale = 8
    y = (0, 1)
    message = (-7, 7)
    source_scaled = tuple(scale * value for value in message)
    assert multiply(root, root, q) == y
    assert square_coefficients_one(root) == (-6272, -6272)
    assert (square_coefficients_one(root)[0] - 1) % q == 0
    assert sum(value * value for value in root) >= q - 1

    base = [(0, 0), source_scaled, tuple(-value for value in source_scaled)]
    even_only = [join(even, v0) for even in base]
    assert all(a == b for a, b in (branches(phase, root, q) for phase in even_only))
    assert max(map(len, target_counts(even_only, root, q).values())) == 1
    noise_options = [(-1, 0), v0, v1]
    perturbed = [join(even, odd) for even, odd in product(base, noise_options)]
    targets = target_counts(perturbed, root, q)
    assert len(targets[v0]) == max(map(len, targets.values())) == 3
    for phase in perturbed:
        retained, opposite = branches(phase, root, q)
        correction = multiply(root, phase[1::2], q)
        assert opposite == sub(retained, add(correction, correction, q), q)

    left, right = join(v0, v0), join(source_scaled, v1)
    keep_left, flip_left = branches(left, root, q)
    keep_right, flip_right = branches(right, root, q)
    assert keep_left == keep_right == v0
    assert flip_left == v0 and tuple(centered(c, q) for c in flip_right) == (-112, 112)

    # Couple a single displayed mask in two hypothetical input worlds.
    # Each input phase can be obtained by ordinary affine encryption.
    secret = (1, -1, 0, 1)
    mask = (11, 7, 13, 9)
    masked_secret = multiply(mask, secret, q)
    source_left = sub(left, masked_secret, q), mask
    source_right = sub(right, masked_secret, q), mask
    assert tuple(project(p, root, q) for p in source_left) == tuple(
        project(p, root, q) for p in source_right
    )

    return {
        "modulus": q,
        "primes": [17, 41],
        "negacyclic_base_degree": 2,
        "centered_root": root,
        "root_squared_coefficient_norm": sum(value * value for value in root),
        "lift_square_coeff_one": square_coefficients_one(root)[0],
        "squared_norm_lower_bound": q - 1,
        "scale": scale,
        "source_messages": [v0, message],
        "unit_error": "X",
        "same_retained_phase": keep_left,
        "centered_flipped_phases": [flip_left, tuple(centered(c, q) for c in flip_right)],
        "max_targets_in_an_even_only_fiber": 1,
        "max_targets_in_a_perturbed_fiber": max(map(len, targets.values())),
        "full_domain_labels_required": q ** 2,
        "equal_projected_affine_ciphertext_witness": True,
    }


def main():
    print(json.dumps({
        "composite_fiber": composite_fiber(),
        "unit_noise_crossing": crossing(),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
