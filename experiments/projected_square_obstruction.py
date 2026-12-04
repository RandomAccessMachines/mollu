"""Check the five secret witnesses for projected squaring in a relative ring."""

from itertools import product
import json
from pathlib import Path


def ambient_square(secret, modulus, rank, lower_generator):
    result = {}
    for (left, left_value), (right, right_value) in product(secret.items(), repeat=2):
        crossings, offset = divmod(left + right, rank)
        lifted = left_value * right_value * pow(lower_generator, crossings, modulus)
        result[offset] = (result.get(offset, 0) + lifted) % modulus
    return {offset: value for offset, value in result.items() if value}


def witness(modulus, rank, lower_degree):
    nonresidue = next(x for x in range(2, modulus) if pow(x, (modulus - 1) // 2, modulus) == modulus - 1)
    assert (modulus - 1) % (2 * lower_degree) == 0 and rank % 2 == 0
    lower_generator = pow(nonresidue, (modulus - 1) // (2 * lower_degree), modulus)
    assert pow(lower_generator, lower_degree, modulus) == modulus - 1

    half = rank // 2
    secrets = ({}, {0: 1}, {0: -1}, {half: 1}, {half: -1})
    projected_squares = tuple(pow(secret.get(0, 0), 2, modulus) for secret in secrets)
    assert projected_squares == (0, 1, 1, 0, 0)
    square_strands = tuple(ambient_square(s, modulus, rank, lower_generator) for s in secrets)
    assert square_strands == ({}, {0: 1}, {0: 1}, {0: lower_generator}, {0: lower_generator})

    # Averaging over each sign pair cancels every affine first-degree term.
    inverse_two = pow(2, -1, modulus)
    one_square_value = (sum(projected_squares[1:3]) * inverse_two - projected_squares[0]) % modulus
    half_square_value = (sum(projected_squares[3:5]) * inverse_two - projected_squares[0]) % modulus
    asserted_image = one_square_value * lower_generator % modulus
    if asserted_image == half_square_value:
        raise ValueError("the five projections did not give a contradiction")
    print(f"prime={modulus}, rank={rank}, Z={lower_generator}: linearity requires {asserted_image}, target {half_square_value}")


if __name__ == "__main__":
    witness(17, 4, 2)
    root = Path(__file__).resolve().parents[1]
    price = json.loads((root / "benchmarks/batch-250-split-rms-energy.json").read_text())
    profile = next(row for row in price["canonical_early_drop_witnesses"] if row["field"] == 14_155_777)
    for modulus in (profile["q0"], profile["dropped_prime"]):
        witness(modulus, 256, 64)
