"""Exact discrete activation, negacyclic encoding, and polynomial baseline."""

from fractions import Fraction
from itertools import combinations, product
import json
from math import prod


FIRST = {"kernel": (1, 1, -1, 1, -1, -1, 1, 1), "bias": (-1, 0, 1, -1, 0, 1, -1, 1)}
SECOND = {"kernel": (1, -1, 1, 1, 1, -1, 1, 1), "bias": (0, 1, -1, 0, 1, 0, -1, 0)}
OUTPUT_WITNESSES = (
    ((3, (-1, 0, -1, 0, -1, -1, 0, 0)), (0, (-1, 1, 0, 0, -1, 0, 1, 0))),
    ((0, (0, -1, -1, 0, 1, -1, -1, 0)), (3, (0, 1, 1, 0, 1, 1, 1, 0))),
    ((0, (0, -1, -1, 0, 1, -1, -1, -1)), (3, (0, 0, 0, -1, 1, 1, 1, 0))),
    ((0, (1, -1, -1, 0, 0, 0, -1, -1)), (3, (1, 0, 1, 0, 1, 1, 0, -1))),
    ((0, (1, -1, 0, -1, 0, 1, -1, -1)), (3, (1, 0, 1, 0, -1, 1, 1, -1))),
    ((0, (1, -1, 0, -1, -1, -1, -1, -1)), (3, (1, -1, -1, 1, 0, 1, 0, 0))),
    ((1, (-1, -1, 1, -1, -1, 1, -1, -1)), (1, (1, 1, 1, -1, 1, -1, 0, 1))),
    ((1, (-1, -1, 1, -1, 0, 1, -1, -1)), (1, (1, 1, 1, -1, 1, -1, -1, 1))),
    ((0, (-1, -1, 1, -1, 1, 1, -1, -1)), (3, (1, -1, -1, 1, 1, 1, 1, -1))),
)


def threshold(x, t=2):
    return -1 if x <= -t else 1 if x >= t else 0


def signed_lookup(radius, threshold_value, stride):
    table = [None] * stride
    for x in range(-radius, radius + 1):
        quotient, residue = divmod(x, stride)
        value = (-1 if quotient % 2 else 1) * threshold(x, threshold_value)
        if table[residue] is not None and table[residue] != value:
            return None
        table[residue] = value
    return tuple(0 if value is None else value for value in table)


def evaluate_table(table, x):
    quotient, residue = divmod(x, len(table))
    return (-1 if quotient % 2 else 1) * table[residue]


def affine(stage, inputs):
    return tuple(bias + sum(weight * inputs[(row + column) % len(inputs)]
                            for column, weight in enumerate(stage["kernel"]))
                 for row, bias in enumerate(stage["bias"]))


def support(first, output):
    return {("first", value) for value in first} | {("output", value) for value in output}


def solve(system):
    matrix = [list(map(Fraction, row)) for row in system]
    for col in range(len(matrix)):
        pivot = next(row for row in range(col, len(matrix)) if matrix[row][col])
        matrix[pivot], matrix[col] = matrix[col], matrix[pivot]
        row = matrix[col]
        divisor = row[col]
        matrix[col] = row = [entry / divisor for entry in row]
        for j, target in enumerate(matrix):
            if j != col and target[col]:
                factor = target[col]
                matrix[j] = [value - factor * entry for value, entry in zip(target, row, strict=True)]
    return tuple(row[-1] for row in matrix)


def discrete_minimax(positive_points, terms):
    """Alternating residual certificate on the positive half of the signed grid."""
    powers = {x: tuple(Fraction(x, 16) ** (2*j + 1) for j in range(terms))
              for x in positive_points}
    if terms == len(positive_points):
        return solve([(*powers[x], threshold(x)) for x in positive_points]), Fraction(0), positive_points
    for support in combinations(positive_points, terms + 1):
        solution = solve([(*powers[x], (-1) ** i, threshold(x)) for i, x in enumerate(support)])
        coeffs, error = solution[:-1], abs(solution[-1])
        residuals = [sum(c * power for c, power in zip(coeffs, powers[x], strict=True)) - threshold(x)
                     for x in positive_points]
        if max(map(abs, residuals)) == error:
            return coeffs, error, support
    raise ValueError("no feasible alternating residual on the declared grid")


def residual_row(row, inputs, radius):
    scores = affine(FIRST, inputs)
    coefficients = [0] * (2*radius + 1)
    for offset, weight in enumerate(SECOND["kernel"]):
        z = scores[(row + offset) % len(scores)]
        coefficients[z+radius] += weight
    return coefficients


def shared_polynomial_circuit_bound():
    """Lower bound on max final clear error for a shared polynomial of degree <=16."""
    radius = len(OUTPUT_WITNESSES)
    witnesses, bounds = [], []
    for index, (first, second) in enumerate(OUTPUT_WITNESSES):
        left, right = (residual_row(*probe, radius) for probe in (first, second))
        diff = [b-a for a, b in zip(left, right, strict=True)]
        assert diff == [-value for value in reversed(diff)]
        coefficients = diff[radius+1:]
        # Check both output slots with error <= E, then divide the difference by two.
        # Antisymmetry leaves the odd part of the activation residual on x > 0.
        assert coefficients[index] and not any(coefficients[index+1:])
        bounds.append((1 + sum(abs(c) * bound for c, bound in zip(coefficients[:index], bounds, strict=True)))
                      / Fraction(abs(coefficients[index])))
        witnesses.append({"probes": (first, second), "odd_residual_coefficients": coefficients})
    domain = range(1, len(witnesses)+1)
    weights = [Fraction(1, j * prod(j*j-k*k for k in domain if k != j)) for j in domain]
    assert all(sum(w * j**d for j, w in zip(domain, weights, strict=True)) == 0 for d in range(1, 17, 2))
    constant = abs(sum(w * threshold(j) for j, w in zip(domain, weights, strict=True)))
    lower = constant / sum(abs(w)*bound for w, bound in zip(weights, bounds, strict=True))
    assert lower > Fraction(1, 4)
    return {"maximum_degree": 16, "final_max_abs_error_lower_bound": str(lower),
            "odd_residual_bounds_per_unit_final_error": list(map(str, bounds)), "witnesses": witnesses}


def report():
    radius, cut, stride = 9, 2, 16
    checked_intervals = 0
    for r in range(1, 25):
        for t in range(1, r + 1):
            for m in range(1, 2*r + 2):
                assert (signed_lookup(r, t, m) is not None) == (m >= r + t)
                checked_intervals += 1

    folded = signed_lookup(radius, cut, stride)
    assert folded is not None and signed_lookup(radius, cut, 8) is None
    padded = tuple(threshold(x - radius) for x in range(32))
    variants = (folded, padded)
    first_domain, second_domain, candidates = set(), set(), {}
    for inputs in product((-1, 0, 1), repeat=8):
        preacts = affine(FIRST, inputs)
        outputs = affine(SECOND, tuple(map(threshold, preacts)))
        candidates[inputs] = (preacts, outputs, support(preacts, outputs))
        first_domain.update(preacts)
        second_domain.update(outputs)
        for table, shift in zip(variants, (0, radius), strict=True):
            realized = tuple(evaluate_table(table, x + shift) for x in preacts)
            assert realized == tuple(map(threshold, preacts))
            assert affine(SECOND, realized) == outputs
    assert first_domain == set(range(-9, 10))
    assert min(second_domain) >= -9 and max(second_domain) <= 9

    fixture_inputs = [tuple(-w for w in FIRST["kernel"]), tuple(FIRST["kernel"][(j-2) % 8] for j in range(8))]
    uncovered = support(first_domain, second_domain).difference(*(candidates[inputs][2] for inputs in fixture_inputs))
    output_vectors = {candidates[inputs][1] for inputs in fixture_inputs}
    while uncovered:
        inputs = max(candidates, key=lambda inputs: (len(candidates[inputs][2] & uncovered),
                                                     candidates[inputs][1] not in output_vectors))
        covered = candidates[inputs][2] & uncovered
        if not covered:
            raise ValueError("unreachable fixture point")
        fixture_inputs.append(inputs)
        uncovered -= covered
        output_vectors.add(candidates[inputs][1])
    for inputs, (_, output, _) in candidates.items():
        if len(fixture_inputs) == 16:
            break
        if output not in output_vectors:
            fixture_inputs.append(inputs)
            output_vectors.add(output)
    assert len(fixture_inputs) == len(set(fixture_inputs)) == 16
    assert len(output_vectors) >= 12
    cases = [{"input": inputs, "first": candidates[inputs][0], "output": candidates[inputs][1]}
             for inputs in fixture_inputs]
    assert first_domain == {value for case in cases for value in case["first"]}
    assert second_domain == {value for case in cases for value in case["output"]}

    grid_budget = Fraction(1, 40)
    errors = []
    for terms in range(10):
        coeffs, error, alternating_points = discrete_minimax(tuple(range(1, radius + 1)), terms)
        errors.append({"degree": max(0, 2*terms - 1), "error": str(error), "support": alternating_points})
        if error <= grid_budget:
            polynomial = [str(value) for c in coeffs for value in (0, c)] if terms else ["0"]
            break
    else:
        raise AssertionError("budget is infeasible on the signed grid")

    return {
        "first": FIRST, "second": SECOND, "cases": cases, "polynomial": polynomial,
        "polynomial_input_divisor": 16, "polynomial_grid_budget": str(grid_budget),
        "polynomial_errors": errors, "polynomial_output_error_radius": str(8 * error),
        "shared_polynomial_circuit_bound": shared_polynomial_circuit_bound(),
        "public_fixture_count": len(cases), "public_fixture_distinct_outputs": len(output_vectors),
        "exact_input_vectors": 3**8,
        "exact_interval_cases": checked_intervals, "first_domain": sorted(first_domain),
        "second_domain": sorted(second_domain), "folded_table": folded, "padded_table": padded,
        "input_radius": radius, "activation_threshold": cut, "least_integer_stride": radius + cut,
        "folded_stride": stride, "padded_stride": 32,
        "short_stride_conflicts": [{"stride": m, "x": -9, "paired_x": -9 + m,
                                    "values": (threshold(-9), threshold(-9 + m))} for m in (8, 10)],
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
