"""Exact coefficient-domain oracle for the terminal quadratic classifier."""

import hashlib
import json
from collections import defaultdict
from pathlib import Path


MODEL = Path(__file__).resolve().parents[1] / "benchmarks/batch-040-centered-digits-model.json"
FEATURES, CLASSES, ANCHOR, PLAINTEXT_MODULUS = 64, 10, 32, 65537


def ternary_word(index):
    return sum(((index >> bit) & 1) * 3**bit for bit in range(6))


def signed_monomial(exponent, degree):
    reduced = exponent % (2 * degree)
    return (reduced, 1) if reduced < degree else (reduced - degree, -1)


def compile_weights(model):
    inactive = (ANCHOR - 1) % FEATURES
    if any(row[inactive] for row in model["edge"]):
        raise ValueError("the omitted edge has nonzero weight")
    order = list(range(ANCHOR, FEATURES)) + list(range(ANCHOR))
    linear, edge = [], []
    for row in range(CLASSES):
        old = [model["linear"][row][j] for j in order]
        linear.append([-sum(old[i + 1:]) for i in range(FEATURES - 1)] + [sum(old)])
        edge.append([model["edge"][row][j] for j in order])
    return order, linear, edge


def masks(degree, stride, linear, edge):
    groups = []
    for first in range(0, CLASSES, stride):
        pair = []
        for rows, power in ((linear, 1), (edge, 2)):
            poly = defaultdict(int)
            for cls in range(first, min(first + stride, CLASSES)):
                for i, weight in enumerate(rows[cls]):
                    index, sign = signed_monomial(cls - first - power * stride * ternary_word(i), degree)
                    poly[index] += sign * weight
            pair.append({i: w for i, w in poly.items() if w})
        groups.append(pair)
    return groups


def encoded_image(pixels, order, degree, stride):
    image = [pixels[j] for j in order]
    words = [left - right for left, right in zip(image, image[1:])] + image[:1]
    poly = defaultdict(int)
    for i, word in enumerate(words):
        index, sign = signed_monomial(stride * ternary_word(i), degree)
        poly[index] += sign * word
    return poly


def sparse_square(poly, degree):
    result = defaultdict(int)
    for left, a in poly.items():
        for right, b in poly.items():
            coefficient, sign = signed_monomial(left + right, degree)
            result[coefficient] += sign * a * b
    return result


def product_coordinate(poly, mask, target, degree):
    total = 0
    for offset, weight in mask.items():
        other, sign = signed_monomial(target - offset, degree)
        total += sign * poly.get(other, 0) * weight
    return total


def evaluate(pixels, order, groups, biases, degree, stride):
    poly = encoded_image(pixels, order, degree, stride)
    square = sparse_square(poly, degree)
    values = []
    for first, (linear, edge) in enumerate(groups):
        for target in range(min(stride, CLASSES - len(values))):
            subtotal = product_coordinate(square, edge, target, degree)
            subtotal += product_coordinate(poly, linear, target, degree)
            values.append(biases[first * stride + target] + subtotal)
    return values


def geometry_receipt(degree, stride, records, order, linear, edge, biases, midpoint, radius):
    groups = masks(degree, stride, linear, edge)
    bound, peak = 2 * stride * ternary_word(FEATURES - 1) + stride - 1, 0
    if bound >= degree:
        raise ValueError("the non-wrapping premise does not hold")
    for record in records:
        scores = evaluate(record["pixels"], order, groups, biases, degree, stride)
        if scores != record["scores"]:
            raise ValueError(f"coefficient product returned {scores} instead of {record['scores']}")
        peak = max(peak, *(abs(a - b) for a, b in zip(scores, midpoint)))

    # A conservative external noise model for BGV's native scale-1
    # phase p/T+e. This bounds all allowed input words and assumes a
    # centered coefficient error at most 19 at fresh encryption.
    linear_norm = max(sum(map(abs, l.values())) + 2 * FEATURES * 16 * sum(map(abs, e.values())) for l, e in groups)
    square_norm = max(degree * sum(map(abs, e.values())) for _, e in groups)
    bgv_bound = radius + PLAINTEXT_MODULUS * 19 * linear_norm + PLAINTEXT_MODULUS**2 * 19**2 * square_norm
    image = encoded_image(records[0]["pixels"], order, degree, stride)
    square = sparse_square(image, degree)
    out = {j: product_coordinate(square, groups[0][1], j, degree) +
           product_coordinate(image, groups[0][0], j, degree) for j in range(degree)}
    for j in range(stride):
        out[j] += biases[j] - midpoint[j]
    direct_next_square = product_coordinate(out, out, 0, degree)
    expected_next_square = (records[0]["scores"][0] - midpoint[0])**2
    assert expected_next_square == out[0]**2 and direct_next_square != expected_next_square
    return {
        "ring_degree": degree,
        "class_stride": stride,
        "output_groups": len(groups),
        "complete_fixture_records": len(records),
        "maximum_fixture_centered_score": peak,
        "max_exponent_difference": bound,
        "linear_mask_l1_by_group": [sum(map(abs, l.values())) for l, _ in groups],
        "edge_mask_l1_by_group": [sum(map(abs, e.values())) for _, e in groups],
        "one_limb_raw_input_plus_output_bytes": (2 + 3 * len(groups)) * degree * 8,
        "reference_pointwise_polynomial_products": 3 + 5 * len(groups),
        "factored_pointwise_polynomial_products": 5 * len(groups),
        "coefficient_error_model": {
            "fresh_error_bound_assumed": 19,
            "linear_multiplier_l1_bound": linear_norm,
            "quadratic_term_infinity_bound_per_error_squared": square_norm,
            "bgv_sufficient_strict_q_lower_bound": 2 * bgv_bound,
        },
        "direct_next_square_counterexample": {
            "fixture_index": 0,
            "expected": expected_next_square,
            "computed": direct_next_square,
        },
    }


def run():
    raw = MODEL.read_bytes()
    model = json.loads(raw)
    records = model["cases"] + model["extremal_cases"]
    order, linear, edge = compile_weights(model)
    words = {ternary_word(i) for i in range(FEATURES)}
    assert len(words) == FEATURES
    for a in words:
        for b in words:
            if (a + b) % 2 == 0 and (a + b) // 2 in words:
                assert a == b

    # This overload has the same stride as one output at N8192. It
    # breaks the wrap premise at N4096 and actually changes scores.
    degree, stride = 4096, 10
    overloaded = masks(degree, stride, linear, edge)
    record = records[0]
    bad = evaluate(record["pixels"], order, overloaded, model["bias"], degree, stride)
    assert bad != record["scores"]
    radius = max(max(abs(r["min"] - c), abs(r["max"] - c)) for r, c in zip(model["ranges"], model["midpoint"]))
    return {
        "model_sha256": hashlib.sha256(raw).hexdigest(),
        "anchor": ANCHOR,
        "inactive_edge": ANCHOR - 1,
        "checked_progression_pairs": len(words)**2,
        "maximum_word": max(words),
        "maximum_absolute_transformed_linear_weight": max(abs(w) for row in linear for w in row),
        "centered_score_bound": radius,
        "geometries": [
            geometry_receipt(degree, stride, records, order, linear, edge, model["bias"], model["midpoint"], radius)
            for degree, stride in ((8192, 10), (4096, 5))
        ],
        "overload_counterexample": {"degree": degree, "stride": stride, "fixture_index": 0,
                                    "got": bad, "want": record["scores"]},
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
