"""Train Batch 040's digit classifier and replay its exact score envelopes."""

import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from math import isqrt
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "benchmarks/batch-040-centered-digits-model.json"
ARCHIVE_SHA256 = "0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0"
PIXELS, CLASSES, PIXEL_MAX = 64, 10, 16
SCORE_SCALE, FIXTURE_COUNT = 4096, 32
DATASET = {
    "attribution": "E. Alpaydin and C. Kaynak (1998), Optical Recognition of Handwritten Digits, UCI Machine Learning Repository",
    "doi": "https://doi.org/10.24432/C50P49",
    "license": "https://creativecommons.org/licenses/by/4.0/",
    "archive_sha256": ARCHIVE_SHA256,
    "train": "optdigits.tra",
    "test": "optdigits.tes",
    "adaptation": "Integer ridge model and scored fixtures from the first 32 supplied test records",
}


def score(linear, edge, bias, pixels):
    return bias + sum(
        w * pixels[i] + v * (pixels[i] - pixels[(i + 1) % len(pixels)]) ** 2
        for i, (w, v) in enumerate(zip(linear, edge, strict=True))
    )


def scores(model, pixels):
    return [score(w, v, b, pixels) for w, v, b in zip(model["linear"], model["edge"], model["bias"], strict=True)]


def cycle_minimum(linear, edge, bias, limit):
    """Return a minimum, with a witness, by fixing the cycle's first pixel."""
    values = range(limit + 1)
    transitions = [
        [[w * previous + v * (previous - following) ** 2 for previous in values] for following in values]
        for w, v in zip(linear, edge, strict=True)
    ]
    best = None
    for first in values:
        costs = {first: 0}
        parents = []
        for transition in transitions[:-1]:
            selected = [min((cost + row[previous], previous) for previous, cost in costs.items())
                        for row in transition]
            costs = {i: cost for i, (cost, _) in enumerate(selected)}
            parents.append([previous for _, previous in selected])
        value, last = min((cost + transitions[-1][first][previous], previous)
                          for previous, cost in costs.items())
        value += bias
        if best is None or value < best[0]:
            path = [last]
            for row in reversed(parents):
                path.append(row[path[-1]])
            best = value, list(reversed(path))
    return best


def score_range(linear, edge, bias, limit=PIXEL_MAX):
    low, minimizer = cycle_minimum(linear, edge, bias, limit)
    neg_high, maximizer = cycle_minimum([-x for x in linear], [-x for x in edge], -bias, limit)
    high = -neg_high
    if score(linear, edge, bias, minimizer) != low or score(linear, edge, bias, maximizer) != high:
        raise ValueError("range witness score does not match the extremum")
    term_low = bias + sum(min(0, limit * w) for w in linear) + sum(min(0, limit**2 * v) for v in edge)
    term_high = bias + sum(max(0, limit * w) for w in linear) + sum(max(0, limit**2 * v) for v in edge)
    if not term_low <= low <= high <= term_high:
        raise ValueError("exact range lies outside the termwise enclosure")
    return {"min": low, "max": high, "min_pixels": minimizer, "max_pixels": maximizer,
            "termwise_min": term_low, "termwise_max": term_high}


def exhaustive_sanity():
    comparisons = 0
    for width in range(1, 5):
        for limit in (0, 1, 2, 3):
            for variation in range(4):
                linear = [((3*i + variation) % 7) - 3 for i in range(width)]
                edge = [((5*i + 2*variation) % 7) - 3 for i in range(width)]
                bias = 5 - variation
                brute = [score(linear, edge, bias, x) for x in product(range(limit + 1), repeat=width)]
                measured = score_range(linear, edge, bias, limit)
                if (measured["min"], measured["max"]) != (min(brute), max(brute)):
                    raise ValueError("dynamic program disagrees with exhaustive enumeration")
                comparisons += 1
    return comparisons


def prime(value):
    if value < 2:
        return False
    return value == 2 or (value % 2 != 0 and all(value % divisor for divisor in range(3, isqrt(value) + 1, 2)))


def first_batching_prime(capacity, degree):
    step = 2 * degree
    candidate = 1 + ((capacity + step - 2) // step) * step
    while not prime(candidate):
        candidate += step
    return candidate


def centered_plan(intervals, centered):
    midpoint = [(lo + hi) // 2 if centered else 0 for lo, hi in intervals]
    radius = max(max(hi - center, center - lo) for (lo, hi), center in zip(intervals, midpoint, strict=True))
    capacity = 2 * radius + 1
    return {"midpoint": midpoint, "maximum_absolute_word": radius, "minimum_odd_capacity": capacity,
            "first_batching_primes": {str(n): first_batching_prime(capacity, n) for n in (4096, 8192)}}


def exact_metadata(model):
    ranges = [score_range(w, v, b) for w, v, b in zip(model["linear"], model["edge"], model["bias"], strict=True)]
    termwise = [(r["termwise_min"], r["termwise_max"]) for r in ranges]
    exact = [(r["min"], r["max"]) for r in ranges]
    plans = {"untouched_termwise": centered_plan(termwise, False),
             "termwise_midpoint": centered_plan(termwise, True), "certified_midpoint": centered_plan(exact, True)}
    extremal_cases = [
        {"pixels": pixels, "scores": scores(model, pixels), "label": -1}
        for r in ranges for pixels in (r["min_pixels"], r["max_pixels"])
    ]
    return {"ranges": ranges, "plans": plans, "midpoint": plans["certified_midpoint"]["midpoint"],
            "extremal_cases": extremal_cases, "small_exhaustive_comparisons": exhaustive_sanity()}


def verify(model):
    if model.get("dataset") != DATASET or model.get("score_scale") != SCORE_SCALE:
        raise ValueError("dataset or score scale differs from the frozen experiment")
    for field in ("linear", "edge"):
        if len(model[field]) != CLASSES or any(len(row) != PIXELS or any(type(x) is not int for x in row)
                                               for row in model[field]):
            raise ValueError(f"malformed {field} weights")
    if len(model["bias"]) != CLASSES or any(type(x) is not int for x in model["bias"]):
        raise ValueError("malformed bias weights")
    for field, value in exact_metadata(model).items():
        if model.get(field) != value:
            raise ValueError(f"stored {field} disagrees with exact replay")
    if len(model["cases"]) != FIXTURE_COUNT:
        raise ValueError("unexpected held-out fixture count")
    for case in model["cases"]:
        if (len(case["pixels"]) != PIXELS or any(type(x) is not int or not 0 <= x <= PIXEL_MAX for x in case["pixels"])
                or type(case["label"]) is not int or not 0 <= case["label"] < CLASSES
                or case["scores"] != scores(model, case["pixels"])):
            raise ValueError("invalid held-out fixture or score")


def rounded_solution(gram, rhs, solution):
    """Certify each floating solve is far enough inside its exact rounding cell."""
    coefficient_factors = [SCORE_SCALE] + [SCORE_SCALE // 16] * PIXELS + [SCORE_SCALE // 256] * PIXELS
    matrix = gram.tolist()
    means = [Fraction(value, matrix[0][0]) for value in matrix[0][1:]]
    mean_norm = sum(map(abs, means))
    count = matrix[0][0] // 256**2
    rounded = []
    for column, rhs_column in zip(solution.T.tolist(), rhs.T.tolist(), strict=True):
        entries = [Fraction(value) for value in column]
        # All denominators are powers of two. Use their least common multiple for the residual.
        denominator = max(entry.denominator for entry in entries)
        numerators = [entry.numerator * (denominator // entry.denominator) for entry in entries]
        residual = [Fraction(target * denominator - sum(a*b for a, b in zip(row, numerators, strict=True)),
                             denominator * 256**2) for row, target in zip(matrix, rhs_column, strict=True)]
        # After eliminating the intercept, the ridge Gram matrix has minimum eigenvalue >= 1.
        # The L1 norm of the residual bounds its L2 norm, hence all slope errors.
        slope_error = sum(abs(r - mean * residual[0]) for r, mean in zip(residual[1:], means, strict=True))
        intercept_error = abs(residual[0]) / count + mean_norm * slope_error
        parameters = []
        for entry, factor, error in zip(entries, coefficient_factors,
                                        [intercept_error] + [slope_error] * (2 * PIXELS), strict=True):
            scaled = factor * entry
            integer = round(scaled)
            if abs(scaled - integer) + factor * error >= Fraction(499, 1000):
                raise ValueError("floating solve did not certify the exact ridge rounding cell")
            parameters.append(integer)
        rounded.append(parameters)
    return rounded


def train(path):
    import numpy as np

    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("unexpected optdigits archive")
    with ZipFile(BytesIO(raw)) as archive:
        rows_train, rows_test = (np.loadtxt(BytesIO(archive.read(DATASET[name])), delimiter=",", dtype=np.int64)
                                 for name in ("train", "test"))
    if rows_train.shape != (3823, PIXELS + 1) or rows_test.shape != (1797, PIXELS + 1):
        raise ValueError("unexpected train/test shape")

    def features(rows):
        pixels, labels = rows[:, :-1], rows[:, -1]
        if np.any((pixels < 0) | (pixels > 16)) or np.any((labels < 0) | (labels >= CLASSES)):
            raise ValueError("dataset value out of bounds")
        edge = (pixels - np.roll(pixels, -1, axis=1))**2
        # Integer design scaled by 256. The normal-equation products fit in signed 64 bits.
        return np.column_stack((np.full(len(rows), 256, dtype=np.int64), pixels * 16, edge)), labels

    design, labels = features(rows_train)
    test_design, test_labels = features(rows_test)
    gram = design.T @ design
    index = np.arange(1, len(gram))
    gram[index, index] += 256**2
    rhs = (design.T @ np.eye(CLASSES, dtype=np.int64)[labels]) * 256
    solution = np.linalg.solve(gram / 256**2, rhs / 256**2)
    trained = rounded_solution(gram, rhs, solution)
    model = {"dataset": DATASET, "score_scale": SCORE_SCALE, "linear": [x[1:PIXELS+1] for x in trained],
             "edge": [x[PIXELS+1:] for x in trained], "bias": [x[0] for x in trained]}
    clear_outputs = (np.asarray(model["bias"]) + rows_test[:, :-1] @ np.asarray(model["linear"]).T
                     + test_design[:, PIXELS+1:] @ np.asarray(model["edge"]).T)
    integer_correct = int(np.count_nonzero(clear_outputs.argmax(axis=1) == test_labels))
    fit_correct = int(np.count_nonzero((test_design @ solution).argmax(axis=1) == test_labels))
    model["training"] = {"rows": len(rows_train), "held_out_rows": len(rows_test), "ridge": 1,
                         "held_out_integer_correct": integer_correct, "held_out_float_correct": fit_correct,
                         "held_out_integer_accuracy": f"{integer_correct}/{len(rows_test)}",
                         "certified_distance_from_rounding_threshold": "1/1000", "numpy": np.__version__}
    model["cases"] = [{"pixels": rows_test[i, :-1].tolist(), "scores": clear_outputs[i].tolist(),
                       "label": int(test_labels[i])} for i in range(FIXTURE_COUNT)]
    if any(case["scores"] != scores(model, case["pixels"]) for case in model["cases"]):
        raise ValueError("vectorized score differs from the integer reference")
    model.update(exact_metadata(model))
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="retrain from the pinned UCI archive and print the model as JSON")
    parser.add_argument("--verify", type=Path, metavar="MODEL", help="replay exact claims without the training archive")
    args = parser.parse_args()
    if args.archive is not None and args.verify is not None:
        parser.error("choose training or exact replay")
    if args.archive is not None:
        model = train(args.archive)
        print(json.dumps(model, indent=2, sort_keys=True))
    else:
        model = json.loads((args.verify or DEFAULT_MODEL).read_bytes())
        verify(model)
        print("Batch 040 exact ranges, centered capacities, extremal witnesses and held-out fixture scores verified")


if __name__ == "__main__":
    main()
