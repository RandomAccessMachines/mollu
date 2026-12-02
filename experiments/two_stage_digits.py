"""Fit the frozen Batch 046 integer classifier and replay its exact model contract."""

import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from math import lcm
from pathlib import Path
from zipfile import ZipFile

from experiments.centered_digits import (
    ARCHIVE_SHA256, CLASSES, DATASET as BASE_DATASET, PIXELS, ROOT, first_batching_prime, score_range,
)


DEFAULT_MODEL = ROOT / "benchmarks/batch-046-learned-two-stage-model.json"
SCHEMA = "mollu/batch-046/learned-two-stage/v1"
DATASET = BASE_DATASET | {"adaptation": "Two integer ridge heads and scored fixtures from the first 64 test records"}
OMITTED_EDGE = 31
ALPHABETS = (2, 3, 4, 16)
HIDDEN_SCALES = (16, 24, 32, 48, 64, 96, 128)
OUTPUT_FACTORS = (1, 2, 4, 8)
FIT_SWEEPS = 4
FIXTURE_ROWS = 64
MAX_CAPACITY = 1 << 18
MIN_GAIN = 4


def digest(value):
    return sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def symbols(pixels, alphabet):
    return [(alphabet * pixel + 8) // 16 for pixel in pixels]


def hidden_values(linear, edge, bias, values, centers):
    squares = [(values[j] - values[(j + 1) % PIXELS]) ** 2 for j in range(PIXELS)]
    return [b - c + sum(a * x + e * y for a, x, e, y in zip(l, values, q, squares, strict=True))
            for l, q, b, c in zip(linear, edge, bias, centers, strict=True)]


def head_values(linear, square, bias, hidden):
    return [b + sum(a * z + q * z**2 for a, q, z in zip(l, s, hidden, strict=True))
            for l, s, b in zip(linear, square, bias, strict=True)]


def first_values(head, values):
    return hidden_values(head["linear"], head["edge"], head["bias"], values, head["centers"])


def second_values(head, hidden):
    return head_values(head["linear"], head["square"], head["bias"], hidden)


def interval_centers(intervals):
    return [(lo + hi) // 2 for lo, hi in intervals]


def radius(intervals, centers):
    return max(max(c - lo, hi - c) for (lo, hi), c in zip(intervals, centers, strict=True))


def quadratic_interval(linear, square, low, high):
    points = [low, high]
    if square:
        vertex = (-linear) // (2 * square)
        points.extend(p for p in (vertex, vertex + 1) if low <= p <= high)
    values = [linear * p + square * p**2 for p in points]
    return min(values), max(values)


def head_intervals(head, hidden_intervals, centers):
    intervals = []
    for linear, square, bias in zip(head["linear"], head["square"], head["bias"], strict=True):
        terms = [quadratic_interval(l, s, lo - c, hi - c)
                 for l, s, (lo, hi), c in zip(linear, square, hidden_intervals, centers, strict=True)]
        intervals.append([bias + sum(lo for lo, _ in terms), bias + sum(hi for _, hi in terms)])
    return intervals


def output_metadata(first, intervals):
    centers = interval_centers(intervals)
    output_radius = radius(intervals, centers)
    hidden_radius = radius(first["intervals"], first["centers"])
    capacity = 2 * max(output_radius, hidden_radius) + 1
    return {"intervals": intervals, "centers": centers, "hidden_radius": hidden_radius,
            "output_radius": output_radius, "combined_centered_capacity": capacity,
            "capacity_bits": (capacity - 1).bit_length(),
            "first_batching_primes": {str(n): first_batching_prime(capacity, n) for n in (4096, 8192)}}


def mixed_witness(first, second):
    """Witness a genuinely degree-four map on the encoded alphabet."""
    weights = first["edge"]
    pure_quads = [[row[i - 1] + row[i] for row in weights] for i in range(PIXELS)]
    for cls, row in enumerate(second["square"]):
        for i in range(PIXELS):
            for j in range(i + 2, PIXELS):
                if i == 0 and j == PIXELS - 1:
                    continue
                coeff = 2 * sum(s * a * b for s, a, b in zip(row, pure_quads[i], pure_quads[j], strict=True))
                if coeff == 0:
                    continue
                grid = [[0 for _ in range(3)] for _ in range(3)]
                for x, y in product(range(3), repeat=2):
                    pixels = [0] * PIXELS
                    pixels[i], pixels[j] = x, y
                    grid[x][y] = second_values(second, first_values(first, pixels))[cls]
                delta = (1, -2, 1)
                difference = sum(delta[x] * delta[y] * grid[x][y] for x, y in product(range(3), repeat=2))
                if difference != 4 * coeff:
                    raise ValueError("mixed finite difference disagrees with the exact quartic coefficient")
                return {"output_class": cls, "pixel_indices": [i, j], "symbol_values": [0, 1, 2],
                        "score_grid": grid, "mixed_fourth_difference": difference,
                        "quartic_coefficient": coeff}
    return None


def certified_rounding(gram, rhs, solved, denominators):
    """Enclose the ridge solution tightly enough to certify all rounded seeds."""
    matrix = gram.tolist()
    count = matrix[0][0]
    unit = lcm(*denominators)
    factors = [unit // d for d in denominators]
    mean_norm = sum(abs(mean) * f for mean, f in zip(matrix[0][1:], factors, strict=True))
    columns = []
    for values, targets in zip(solved.T.tolist(), rhs.T.tolist(), strict=True):
        entries = list(map(Fraction, values))
        common = max(e.denominator for e in entries)
        nums = [e.numerator * (common // e.denominator) for e in entries]
        residual = [target * common - sum(a * b for a, b in zip(row, nums, strict=True))
                    for target, row in zip(targets, matrix, strict=True)]
        # Eliminate the intercept in normalized feature coordinates, where
        # ridge adds the identity to the centered Gram matrix on slopes.
        projected_norm = sum(abs(count * r - mean * residual[0]) * f
                             for r, mean, f in zip(residual[1:], matrix[0][1:], factors, strict=True))
        slope_error = Fraction(projected_norm, common * count * unit)
        intercept_error = Fraction(abs(residual[0]), common * count) + Fraction(mean_norm, count * unit) * slope_error
        column = [round(e) for e in entries]
        for i, (e, w) in enumerate(zip(entries, column, strict=True)):
            rounding_error = intercept_error if i == 0 else slope_error / denominators[i - 1]
            if abs(e - w) + rounding_error >= Fraction(1, 2):
                return None
        columns.append(column)
    return columns


def exact_rounding(gram, rhs):
    """Use fraction-free elimination when the floating enclosure crosses a half-integer."""
    rows = [left + right for left, right in zip(gram.tolist(), rhs.tolist(), strict=True)]
    size = len(rows)
    previous = 1
    for k in range(size - 1):
        pivot = rows[k][k]
        for row in rows[k + 1:]:
            for j in range(k + 1, size + CLASSES):
                row[j], leftover = divmod(pivot * row[j] - row[k] * rows[k][j], previous)
                if leftover:
                    raise ValueError("fraction-free integer elimination lost divisibility")
            row[k] = 0
        previous = pivot
    columns = []
    for cls in range(CLASSES):
        solution = [Fraction(0)] * size
        for j in range(size - 1, -1, -1):
            numerator = rows[j][size + cls] - sum(rows[j][i] * solution[i] for i in range(j + 1, size))
            solution[j] = Fraction(numerator) / rows[j][j]
        if any(sum(a * b for a, b in zip(left, solution, strict=True)) != right[cls]
               for left, right in zip(gram.tolist(), rhs.tolist(), strict=True)):
            raise ValueError("exact solution disagrees with the normal equations")
        columns.append([round(value) for value in solution])
    return columns


def fits_in_i64(np, matrix, weights, target):
    weights_max = np.max(np.abs(weights), axis=1).tolist()
    gram_column_max = np.max(np.abs(matrix), axis=0).tolist()
    bound = sum(a * b for a, b in zip(weights_max, gram_column_max, strict=True))
    if 4 * bound + 2 * int(np.max(np.abs(target))) >= 2**63:
        raise ValueError("integer solver profile exceeds its checked int64 arithmetic envelope")


def fit_integer_head(np, design, labels, denominators, scale):
    if int(np.max(np.abs(design))) ** 2 * len(design) + max(denominators)**2 >= 2**63:
        raise ValueError("normal equations would overflow signed 64 bits")
    if int(np.max(np.abs(design))) * len(design) * scale >= 2**63:
        raise ValueError("normal equation target would overflow signed 64 bits")
    gram = design.T @ design
    gram += np.diag(np.asarray([0] + [d * d for d in denominators], dtype=np.int64))
    rhs = scale * (design.T @ np.eye(CLASSES, dtype=np.int64)[labels])
    norm = np.asarray([1] + denominators, dtype=np.float64)
    solved = np.linalg.solve(gram / norm[:, None] / norm[None, :], rhs / norm[:, None]) / norm[:, None]
    rounded = certified_rounding(gram, rhs, solved, denominators)
    if rounded is None:
        rounded = exact_rounding(gram, rhs)
    coefficients = np.asarray(rounded, dtype=np.int64).T.copy()
    fits_in_i64(np, gram, coefficients, rhs)
    residual = rhs - gram @ coefficients
    for _ in range(FIT_SWEEPS):
        for j, diagonal in enumerate(gram.diagonal().tolist()):
            quotient, rem = np.divmod(residual[j], diagonal)
            opposite = diagonal - rem
            rounding_up = (rem > opposite) | ((rem == opposite) & ((coefficients[j] + quotient) % 2 == 1))
            step = quotient + rounding_up.astype(np.int64)
            if np.any(step):
                # The exact integer minimizer along this coordinate cannot increase the objective.
                if any(diagonal * d * d > 2 * r * d for d, r in zip(step.tolist(), residual[j].tolist(), strict=True)):
                    raise ValueError("coordinate step increased its exact integer objective")
                coefficients[j] += step
                fits_in_i64(np, gram, coefficients, rhs)
                residual -= gram[:, j, None] * step
    if not np.array_equal(residual, rhs - gram @ coefficients):
        raise ValueError("coordinate residual disagrees with independent product")
    return coefficients


def read_rows(np, archive, name, count):
    rows = np.loadtxt(BytesIO(archive.read(DATASET[name])), delimiter=",", dtype=np.int64)
    if rows.shape != (count, PIXELS + 1) or np.any((rows[:, :PIXELS] < 0) | (rows[:, :PIXELS] > 16)):
        raise ValueError(f"unexpected Optdigits {name} image rows")
    if np.any((rows[:, -1] < 0) | (rows[:, -1] >= CLASSES)):
        raise ValueError(f"unexpected Optdigits {name} labels")
    return rows


def first_design(np, rows, alphabet):
    values = (alphabet * rows[:, :PIXELS] + 8) // 16
    edges = (values - np.roll(values, -1, axis=1)) ** 2
    return np.column_stack((np.ones(len(values), dtype=np.int64), values,
                            edges[:, :OMITTED_EDGE], edges[:, OMITTED_EDGE + 1:]))


def second_design(np, hidden):
    return np.column_stack((np.ones(len(hidden), dtype=np.int64), hidden, hidden**2))


def fitted_first(coefficients, alphabet, scale):
    rows = coefficients.T.tolist()
    linear = [row[1:PIXELS + 1] for row in rows]
    edge = [row[PIXELS + 1:PIXELS + 1 + OMITTED_EDGE] + [0] + row[PIXELS + 1 + OMITTED_EDGE:] for row in rows]
    bias = [row[0] for row in rows]
    extrema = [score_range(l, e, b, limit=alphabet) for l, e, b in zip(linear, edge, bias, strict=True)]
    intervals = [[entry["min"], entry["max"]] for entry in extrema]
    return {"score_scale": scale, "linear": linear, "edge": edge, "bias": bias,
            "intervals": intervals, "centers": interval_centers(intervals)}, extrema


def fitted_second(coefficients, scale):
    rows = coefficients.T.tolist()
    return {"score_scale": scale, "linear": [row[1:CLASSES + 1] for row in rows],
            "square": [row[CLASSES + 1:] or [0] * CLASSES for row in rows], "bias": [row[0] for row in rows]}


def select_model(np, fit, calibration):
    candidates = []
    best_key = None
    selected = None
    labels = calibration[:, -1]
    fit_labels = fit[:, -1]

    for q in ALPHABETS:
        fit_input, cal_input = first_design(np, fit, q), first_design(np, calibration, q)
        first_denoms = [q] * PIXELS + [q**2] * (PIXELS - 1)
        for scale in HIDDEN_SCALES:
            w = fit_integer_head(np, fit_input, fit_labels, first_denoms, scale)
            if not np.any(w[PIXELS + 1:]):
                candidates.append({"alphabet_max": q, "hidden_scale": scale, "status": "inactive_first_square"})
                continue
            first, extrema = fitted_first(w, q, scale)
            hidden_fit = second_design(np, fit_input @ w - first["centers"])
            hidden_cal = second_design(np, cal_input @ w - first["centers"])
            first_correct = int(np.count_nonzero((cal_input @ w).argmax(axis=1) == labels))
            linear_features = [scale] * CLASSES
            for factor in OUTPUT_FACTORS:
                output_scale = factor * scale**2
                second_weights = fit_integer_head(np, hidden_fit, fit_labels,
                                                  linear_features + [scale**2] * CLASSES, output_scale)
                linear_weights = fit_integer_head(np, hidden_fit[:, :CLASSES + 1], fit_labels,
                                                  linear_features, output_scale)
                second_correct = int(np.count_nonzero((hidden_cal @ second_weights).argmax(axis=1) == labels))
                linear_correct = int(np.count_nonzero((hidden_cal[:, :CLASSES + 1] @ linear_weights).argmax(axis=1) == labels))
                second = fitted_second(second_weights, output_scale)
                intervals = head_intervals(second, first["intervals"], first["centers"])
                capacity = 2 * radius(intervals, interval_centers(intervals)) + 1
                candidate = {"alphabet_max": q, "hidden_scale": scale, "output_factor": factor,
                             "first_correct": first_correct, "linear_refit_correct": linear_correct,
                             "second_correct": second_correct, "centered_output_capacity": capacity}
                if 40 * second_correct < 37 * len(calibration):
                    status = "calibration_below_gate"
                elif second_correct < max(first_correct, linear_correct) + MIN_GAIN:
                    status = "insufficient_calibration_gain"
                elif capacity > MAX_CAPACITY:
                    status = "output_capacity_exceeds_gate"
                else:
                    status = "no_mixed_quartic_witness"
                    witness = mixed_witness(first, second)
                    if witness is not None:
                        status = "admitted"
                        key = (capacity, radius(first["intervals"], first["centers"]), -second_correct, q, scale, factor)
                        if best_key is None or key < best_key:
                            best_key = key
                            selected = (candidate.copy(), first, second, linear_weights, extrema, witness, intervals)
                candidates.append(candidate | {"status": status})

    if selected is None:
        raise ValueError("no training-only profile passed the frozen accuracy, range and degree gates")
    return selected, candidates


def absolute_word_stats(np, matrix):
    words = np.sort(np.abs(matrix).ravel())
    rank = (95 * len(words) + 99) // 100
    return {"words": len(words), "max": int(words[-1]), "nearest_rank_95th_percentile": int(words[rank - 1])}


def fit_from_archive(path):
    import numpy as np

    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("unexpected Optdigits archive")
    with ZipFile(BytesIO(raw)) as archive:
        training = read_rows(np, archive, "train", 3823)
        calibration_mask = np.arange(len(training)) % 5 == 0
        fit, calibration = training[~calibration_mask], training[calibration_mask]
        selected, candidates = select_model(np, fit, calibration)
        profile, first, second, linear_weights, extrema, witness, intervals = selected
        test = read_rows(np, archive, "test", 1797)

    alphabet = profile["alphabet_max"]
    metadata = output_metadata(first, intervals)
    rq = first_design(np, test, alphabet)
    mask = [i for i in range(PIXELS) if i != OMITTED_EDGE]
    hidden_raw = (rq @ np.column_stack((first["bias"], first["linear"], np.asarray(first["edge"])[:, mask])).T)
    hidden = hidden_raw - first["centers"]
    scores = np.asarray(second["bias"]) + hidden @ np.asarray(second["linear"]).T + hidden**2 @ np.asarray(second["square"]).T
    linear_scores = second_design(np, hidden)[:, :CLASSES + 1] @ linear_weights
    quartic_winner = scores.argmax(axis=1)

    cases = [{"row": i, "pixels": test[i, :PIXELS].tolist(), "label": int(test[i, -1]),
              "hidden": hidden[i].tolist(), "scores": scores[i].tolist()} for i in range(FIXTURE_ROWS)]
    edge_cases = []
    for j, extremum in enumerate(extrema):
        for direction in ("min", "max"):
            values = extremum[f"{direction}_pixels"]
            z = first_values(first, values)
            edge_cases.append({"target_hidden": j, "direction": direction, "symbols": values,
                               "hidden": z, "scores": second_values(second, z)})
    params = {"quantizer": {"alphabet_max": alphabet, "rounding_addend": 8, "denominator": 16},
              "first": first, "second": second, "linear_refit": fitted_second(linear_weights, second["score_scale"])}
    return {"schema": SCHEMA, "dataset": DATASET, "model": params, "model_sha256": digest(params),
            "training": {"fit_rows": len(fit), "calibration_rows": len(calibration), "test_rows": len(test),
                         "fit_rows_sha256": digest(fit.tolist()), "calibration_rows_sha256": digest(calibration.tolist()),
                         "test_rows_sha256": digest(test.tolist()), "fit_sweeps": FIT_SWEEPS,
                         "selected_profile": profile, "calibration_grid": candidates},
            "output_envelope": metadata, "mixed_quartic_witness": witness,
            "fixture": {"held_out_cases": cases, "hidden_extremal_cases": edge_cases,
                        "sha256": digest([cases, edge_cases])},
            "test": {"first_correct": int(np.count_nonzero(hidden_raw.argmax(axis=1) == test[:, -1])),
                     "linear_refit_correct": int(np.count_nonzero(linear_scores.argmax(axis=1) == test[:, -1])),
                     "quartic_correct": int(np.count_nonzero(quartic_winner == test[:, -1])),
                     "quartic_winner_differs_from_first": int(np.count_nonzero(quartic_winner != hidden_raw.argmax(axis=1))),
                     "quartic_winner_differs_from_linear_refit": int(np.count_nonzero(quartic_winner != linear_scores.argmax(axis=1))),
                     "centered_hidden_words": absolute_word_stats(np, hidden),
                     "centered_output_words": absolute_word_stats(np, scores - metadata["centers"])}}


def validate_head(head, width, square_key):
    for key in ("linear", square_key):
        rows = head[key]
        if len(rows) != CLASSES or any(len(row) != width or any(type(x) is not int for x in row) for row in rows):
            raise ValueError(f"unexpected integer {key} shape")
    if len(head["bias"]) != CLASSES or any(type(x) is not int for x in head["bias"]):
        raise ValueError("unexpected integer bias shape")


def verify(receipt):
    if receipt["schema"] != SCHEMA or receipt["dataset"] != DATASET:
        raise ValueError("unexpected Batch 046 receipt or source dataset")
    model = receipt["model"]
    if digest(model) != receipt["model_sha256"]:
        raise ValueError("model digest differs")
    first, second = model["first"], model["second"]
    validate_head(first, PIXELS, "edge")
    validate_head(second, CLASSES, "square")
    validate_head(model["linear_refit"], CLASSES, "square")
    if any(any(row) for row in model["linear_refit"]["square"]):
        raise ValueError("linear calibrator includes a square term")
    q = model["quantizer"]["alphabet_max"]
    if q not in ALPHABETS or model["quantizer"] != {"alphabet_max": q, "rounding_addend": 8, "denominator": 16}:
        raise ValueError("unexpected public quantizer")
    if any(row[OMITTED_EDGE] != 0 for row in first["edge"]) or not any(any(row) for row in first["edge"]):
        raise ValueError("first head violates the omitted-edge or nonlinearity contract")
    extrema = [score_range(l, e, b, limit=q) for l, e, b in zip(first["linear"], first["edge"], first["bias"], strict=True)]
    intervals = [[entry["min"], entry["max"]] for entry in extrema]
    if intervals != first["intervals"] or first["centers"] != interval_centers(intervals):
        raise ValueError("first-stage intervals differ from exact replay")
    metadata = output_metadata(first, head_intervals(second, intervals, first["centers"]))
    if metadata != receipt["output_envelope"] or metadata["combined_centered_capacity"] > MAX_CAPACITY:
        raise ValueError("second-stage interval replay failed or exceeds the configured capacity")
    for linear, square in zip(second["linear"], second["square"], strict=True):
        for a, b, (lo, hi), c in zip(linear, square, intervals, first["centers"], strict=True):
            lower, upper = lo - c, hi - c
            words = [a * z + b * z**2 for z in range(lower, upper + 1)]
            if quadratic_interval(a, b, lower, upper) != (min(words), max(words)):
                raise ValueError("univariate interval differs from exhaustive replay")
    training = receipt["training"]
    profile = training["selected_profile"]
    selected = profile | {"status": "admitted"}
    admitted = [row for row in training["calibration_grid"] if row["status"] == "admitted"]
    if (q != profile["alphabet_max"] or first["score_scale"] != profile["hidden_scale"]
            or profile["hidden_scale"] not in HIDDEN_SCALES or profile["output_factor"] not in OUTPUT_FACTORS
            or second["score_scale"] != profile["output_factor"] * profile["hidden_scale"]**2
            or profile["centered_output_capacity"] != 2 * metadata["output_radius"] + 1
            or 40 * profile["second_correct"] < 37 * training["calibration_rows"]
            or profile["second_correct"] < max(profile["first_correct"], profile["linear_refit_correct"]) + MIN_GAIN
            or selected not in admitted
            or profile["centered_output_capacity"] != min(row["centered_output_capacity"] for row in admitted)):
        raise ValueError("selected profile disagrees with frozen training and capacity gates")
    witness = mixed_witness(first, second)
    if witness is None or receipt["mixed_quartic_witness"] != witness:
        raise ValueError("mixed quartic witness differs from exact replay")
    fixture = receipt["fixture"]
    cases, edge_cases = fixture["held_out_cases"], fixture["hidden_extremal_cases"]
    if len(cases) != FIXTURE_ROWS or len(edge_cases) != 2 * CLASSES or digest([cases, edge_cases]) != fixture["sha256"]:
        raise ValueError("fixture count or digest differs")
    for i, case in enumerate(cases):
        if case["row"] != i or not 0 <= case["label"] < CLASSES or len(case["pixels"]) != PIXELS:
            raise ValueError("unexpected held-out fixture row")
        if any(type(p) is not int or not 0 <= p <= 16 for p in case["pixels"]):
            raise ValueError("held-out fixture symbol outside the public quantizer domain")
        z = first_values(first, symbols(case["pixels"], q))
        if z != case["hidden"] or second_values(second, z) != case["scores"]:
            raise ValueError("fixture held-out scores differ from exact replay")
    for j, case in enumerate(edge_cases):
        cls, direction = j // 2, ("min", "max")[j % 2]
        if case["target_hidden"] != cls or case["direction"] != direction or case["symbols"] != extrema[cls][f"{direction}_pixels"]:
            raise ValueError("fixture hidden extremum differs from cyclic dynamic program")
        z = first_values(first, case["symbols"])
        if z != case["hidden"] or second_values(second, z) != case["scores"]:
            raise ValueError("fixture extremal scores differ from exact replay")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="retrain using the pinned full Optdigits archive")
    parser.add_argument("--verify", type=Path, metavar="MODEL", help="check the model and fixture, optionally retraining")
    args = parser.parse_args()
    if args.archive:
        receipt = fit_from_archive(args.archive)
        verify(receipt)
        if args.verify:
            if receipt != json.loads(args.verify.read_bytes()):
                raise ValueError("retrained receipt differs from frozen artifact")
            print("Batch 046 training, exact quartic witness, intervals, and fixture replay passed")
        else:
            print(json.dumps(receipt, indent=2, sort_keys=True))
    else:
        verify(json.loads((args.verify or DEFAULT_MODEL).read_bytes()))
        print("Batch 046 exact quartic witness, intervals, and fixture replay passed")


if __name__ == "__main__":
    main()
