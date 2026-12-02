"""Check the unimodular output basis for the frozen integer digit model."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.centered_digits import DEFAULT_MODEL, centered_plan, first_batching_prime, score, score_range, scores


def lift(modulus, lower, residue):
    return lower + (residue - lower) % modulus


def joint_basis(model, model_hash):
    if len(model["linear"]) != 10 or len(model["ranges"]) != 10:
        raise ValueError("expected the ten-class frozen model")
    aggregate = {
        "linear": [sum(column) for column in zip(*model["linear"], strict=True)],
        "edge": [sum(column) for column in zip(*model["edge"], strict=True)],
        "bias": sum(model["bias"]),
    }
    total_range = score_range(aggregate["linear"], aggregate["edge"], aggregate["bias"])
    individual = [(row["min"], row["max"]) for row in model["ranges"]]
    transformed = [*individual[:-1], (total_range["min"], total_range["max"])]
    plan = centered_plan(transformed, True)
    modulus = plan["first_batching_primes"]["4096"]
    if modulus != first_batching_prime(1, 4096):
        raise ValueError("the joint basis did not reach the first available batching prime")
    anchors = [midpoint - modulus // 2 for midpoint in plan["midpoint"]]
    if not all(anchor <= lo <= hi < anchor + modulus
               for anchor, (lo, hi) in zip(anchors, transformed, strict=True)):
        raise ValueError("the selected representatives do not cover the exact intervals")

    first = model["ranges"][-1]["min_pixels"].copy()
    second = model["ranges"][-1]["max_pixels"]
    first[0], first[6] = 1, 4
    collision = (scores(model, first)[-1], scores(model, second)[-1])
    if collision[1] - collision[0] != modulus:
        raise ValueError("independent score collision witness changed")

    fixture_cases = [row["pixels"] for row in (*model["cases"], *model["extremal_cases"])]
    additional_witnesses = [first, second, total_range["min_pixels"], total_range["max_pixels"]]
    for pixels in fixture_cases + additional_witnesses:
        original = scores(model, pixels)
        aggregate_value = score(aggregate["linear"], aggregate["edge"], aggregate["bias"], pixels)
        if sum(original) != aggregate_value:
            raise ValueError("combined model weights did not preserve the score sum")
        residues = [value % modulus for value in (*original[:-1], aggregate_value)]
        recovered = [lift(modulus, lower, residue) for lower, residue in zip(anchors, residues, strict=True)]
        inverse = [*recovered[:-1], recovered[-1] - sum(recovered[:-1])]
        if inverse != original:
            raise ValueError("joint residue recovery changed a score")
    return {
        "model_sha256": model_hash,
        "basis": "retain scores 0 through 8 and replace score 9 by the total",
        "determinant": 1,
        "sum_coefficients": aggregate,
        "sum_range": total_range,
        "plan": plan,
        "interval_anchors_at_degree_4096": anchors,
        "independent_prime_at_degree_4096": centered_plan(individual, True)["first_batching_primes"]["4096"],
        "individual_class_9_collision": {"first_pixels": first, "second_pixels": second,
                                         "first_score": collision[0], "second_score": collision[1],
                                         "common_residue": collision[0] % modulus},
        "maximum_absolute_transformed_word": plan["maximum_absolute_word"],
        "released_score_vectors_checked": len(fixture_cases) + len(additional_witnesses),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = parser.parse_args()
    encoded = args.model.read_bytes()
    print(json.dumps(joint_basis(json.loads(encoded), sha256(encoded).hexdigest()), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
