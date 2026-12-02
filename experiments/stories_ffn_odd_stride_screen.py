"""Check ordinary odd-stride FFN geometry and public operand precision."""

import argparse
from fractions import Fraction
import json
import math
import platform
from pathlib import Path

import numpy as np

from experiments.stories_ffn_striped_return_screen import (
    CALIBRATION,
    CanonicalEmbedding,
    FIXTURE_DIGEST,
    HOLDOUT,
    PARAMETERS,
    SLOTS,
    WIDTH,
    diagonal_map,
    digest,
    folds,
    rotate,
)


ROW_STRIDE = 33
HALF = WIDTH // 2
TOP_SHIFTS = (1, 2, 4, 8, 16, 32)
OUTPUT_SHIFTS = tuple(WIDTH << i for i in range(7))


def affine_operands(weights):
    operands = np.zeros((2, SLOTS), dtype=weights.dtype)
    for row, coefficients in enumerate(weights):
        positions = ROW_STRIDE * row + np.arange(HALF)
        operands[0, positions] = coefficients[positions % WIDTH]
        operands[1, positions] = coefficients[(positions + HALF) % WIDTH]
    return operands


def project(values, operands):
    repeated = np.tile(values, (1, SLOTS // WIDTH))
    product = operands[0] * repeated + operands[1] * rotate(repeated, HALF)
    return folds(product, TOP_SHIFTS[:-1])


def down_operands(weights):
    diagonals = {}
    destinations = set()
    for k, row in enumerate(weights):
        for hidden, coefficient in enumerate(row):
            if coefficient == 0:
                continue
            block = hidden // WIDTH * WIDTH
            destination = ROW_STRIDE * (block + (ROW_STRIDE * k) % WIDTH)
            if destination >= SLOTS or destination % WIDTH != k:
                raise ValueError("down destination does not respect the ordinary feature residue")
            offset = (ROW_STRIDE * hidden - destination) % SLOTS
            if offset not in diagonals:
                diagonals[offset] = np.zeros(SLOTS, dtype=weights.dtype)
            if diagonals[offset][destination] != 0:
                raise ValueError("W2 diagonal coordinate collision")
            diagonals[offset][destination] = coefficient
            destinations.add(destination)
    return diagonals, sorted(destinations)


def bsgs_groups(diagonals, width, stride):
    inverse = pow(stride, -1, SLOTS)
    groups = {}
    for offset in sorted(diagonals):
        coordinate = (offset * inverse) % SLOTS
        giant, baby = divmod(coordinate, width)
        giant = (stride * width * giant) % SLOTS
        baby = (stride * baby) % SLOTS
        if (giant + baby) % SLOTS != offset:
            raise ValueError("BSGS partition does not reconstruct physical diagonal")
        groups.setdefault(giant, {})[baby] = offset
    if sum(map(len, groups.values())) != len(diagonals):
        raise ValueError("BSGS silently lost an offset")
    return groups


def bsgs_cost(diagonals, width, stride):
    groups = bsgs_groups(diagonals, width, stride)
    babies = {baby for children in groups.values() for baby in children} - {0}
    giants = set(groups) - {0}
    caps = {shift: 0 for shift in OUTPUT_SHIFTS}
    caps.update({shift: 1 for shift in babies | giants})
    caps.update({shift: 6 for shift in TOP_SHIFTS})
    # Native one-P singleton row, two ciphertext components. This excludes
    # headers, preparation, conjugation and the common relin key.
    coefficient_bytes = sum(2 * (SLOTS * 2) * (level + 1) * (level + 2) * 8
                            for level in caps.values())
    return {"width": width, "baby_rotations": sorted(babies), "giant_rotations": sorted(giants),
            "down_rotations": len(babies) + len(giants), "rotation_key_caps": dict(sorted(caps.items())),
            "rotation_key_coefficient_bytes": coefficient_bytes}


def select_cost(diagonals):
    stock = [bsgs_cost(diagonals, 2**n, 1) for n in range(13)]
    abstract = [bsgs_cost(diagonals, 2**n, ROW_STRIDE) for n in range(8)]
    pinned = stock[0]
    # Pinned Lattigo v6.2.0 stops when baby/giant first reaches 2
    # and uses the previous width on a strict overshoot.
    for index, candidate in enumerate(stock):
        babies, giants = len(candidate["baby_rotations"]), len(candidate["giant_rotations"])
        if babies == 2 * giants and giants:
            pinned = candidate
            break
        if babies > 2 * giants:
            pinned = stock[index - 1]
            break

    def objective(candidate):
        return candidate["down_rotations"], len(candidate["giant_rotations"]), candidate["width"]

    return {"stock_roster": stock, "abstract_roster": abstract, "stock_pinned": pinned,
            "stock_minimum": min(stock, key=objective), "abstract_minimum": min(abstract, key=objective)}


def bsgs_map(diagonals, values, width, stride):
    groups = bsgs_groups(diagonals, width, stride)
    rotations = {baby: rotate(values, baby) for group in groups.values() for baby in group}
    result = np.zeros_like(values)
    for giant, group in groups.items():
        partial = np.zeros_like(values)
        for baby, offset in group.items():
            partial += rotate(diagonals[offset], -giant) * rotations[baby]
        result += rotate(partial, giant)
    return result


def verify_geometry(hidden, selection):
    features = np.arange(WIDTH, dtype=np.int64)[None, :] + 1
    anchors = ROW_STRIDE * np.arange(hidden)
    terms = anchors[:, None] + np.arange(HALF)
    if np.unique(terms).size != hidden * HALF or terms.max() >= SLOTS:
        raise ValueError("row windows overlap or extend beyond the physical orbit")
    residues = np.sort(np.concatenate((terms % WIDTH, (terms + HALF) % WIDTH), axis=1), axis=1)
    if not np.array_equal(residues, np.tile(np.arange(WIDTH), (hidden, 1))):
        raise ValueError("the two planes do not visit every feature once")

    affine_weights = (np.arange(hidden * WIDTH).reshape(hidden, WIDTH) * 11 + 7) % 19 - 9
    exact_gates = project(features, affine_operands(affine_weights))
    if not np.array_equal(exact_gates[:, anchors], features @ affine_weights.T):
        raise ValueError("odd-stride projection differs from the dense integer reference")

    down_weights = (np.arange(hidden * WIDTH).reshape(WIDTH, hidden) * 7 + 3) % 17 + 1
    activation = (np.arange(SLOTS, dtype=np.int64) * 13 + 7) % 23 + 1
    operands, destinations = down_operands(down_weights)
    exact = diagonal_map(operands, activation)
    if np.count_nonzero(exact) != len(destinations):
        raise ValueError("exact W2 partial has unexpected support")
    for name, stride in (("stock_pinned", 1), ("stock_minimum", 1), ("abstract_minimum", ROW_STRIDE)):
        actual = bsgs_map(operands, activation, selection[name]["width"], stride)
        if not np.array_equal(actual, exact):
            raise ValueError(f"{name} BSGS differs from exact W2 diagonal map")
    expected = np.tile(down_weights @ activation[anchors], SLOTS // WIDTH)
    if not np.array_equal(folds(exact, OUTPUT_SHIFTS), expected):
        raise ValueError("the rotate/add tail does not recover ordinary output")


def evaluate(fixture, q, embedding, prepared_down, destinations, rows):
    inputs = np.asarray(fixture["inputs"])[list(rows)]
    w1 = np.asarray(fixture["w1"])
    w3 = np.asarray(fixture["w3"])
    w2 = np.asarray(fixture["w2"])
    step = fixture["complex_step"]
    gate_scale = fixture["gate_scale"]
    polynomial = fixture["antiderivative"]
    anchors = ROW_STRIDE * np.arange(len(w1))
    weights = affine_operands(w1 / gate_scale + 1j * step * w3)
    encoded = [embedding.quantized(embedding.coefficients(operand), q[6]) for operand in weights]
    ideal_gates = project(inputs, weights)
    actual_gates = project(inputs, encoded)
    target_gates = inputs @ w1.T / gate_scale + 1j * step * (inputs @ w3.T)
    if np.max(np.abs(ideal_gates[:, anchors] - target_gates)) >= 1e-12:
        raise ValueError("ideal odd-stride output disagrees with dense gate reference")
    hidden = np.polynomial.chebyshev.chebval(target_gates, polynomial)
    target = (hidden.imag / step) @ w2.T
    target = np.tile(target, (1, SLOTS // WIDTH))
    actual_hidden = np.polynomial.chebyshev.chebval(actual_gates, polynomial)
    ideal_hidden = np.polynomial.chebyshev.chebval(ideal_gates, polynomial)
    down_and_actual = diagonal_map(prepared_down, actual_hidden)
    down_only = diagonal_map(prepared_down, ideal_hidden)
    exact_down = diagonal_map(down_operands(w2)[0], ideal_hidden)
    exact_output = folds(exact_down, OUTPUT_SHIFTS).imag / step
    ideal_error = np.max(np.abs(exact_output - target))
    if ideal_error >= 1e-12:
        raise ValueError("ideal output disagrees with dense FFN reference")
    extracted = down_and_actual.imag / step
    off_anchors = np.ones(SLOTS, dtype=bool)
    off_anchors[destinations] = False
    leakage = extracted.copy()
    leakage[:, destinations] = 0
    leakage_folded = folds(leakage, OUTPUT_SHIFTS)
    output = folds(extracted, OUTPUT_SHIFTS)
    error = output - target
    originals = np.asarray(fixture["expected"])[list(rows)]
    original_error = np.linalg.norm(output[:, :WIDTH] - originals, axis=1)
    original_norms = np.linalg.norm(originals, axis=1)
    relative_error = original_error / np.maximum(original_norms, 2**-20)
    aggregate_relative = np.linalg.norm(original_error) / np.linalg.norm(original_norms)
    if not all(np.isfinite(value).all() for value in (output, error, relative_error, extracted, actual_gates)):
        raise ValueError("nonfinite model output")
    peak = np.max(np.abs(error), axis=1)
    return {
        "maximum_absolute": float(max(peak)),
        "ideal_maximum_absolute": float(ideal_error),
        "down_quantization_only_maximum_absolute": float(np.max(np.abs(folds(down_only, OUTPUT_SHIFTS).imag / step - target))),
        "maximum_gate_error": float(np.max(np.abs(actual_gates - ideal_gates))),
        "maximum_gate_anchor_error": float(np.max(np.abs(actual_gates[:, anchors] - target_gates))),
        "maximum_off_anchor_down_error": float(np.max(np.abs(extracted[:, off_anchors]))),
        "maximum_folded_leakage": float(np.max(np.abs(leakage_folded))),
        "aggregate_original_model_relative": float(aggregate_relative),
        "maximum_original_model_relative": float(max(relative_error)),
        "passes": bool(max(peak) <= 5e-4 and aggregate_relative <= 0.05 and max(relative_error) <= 0.15),
        "rows": [{"index": row, "maximum_absolute": float(peak[i]),
                  "rms": float(np.sqrt(np.mean(error[i] ** 2))),
                  "original_model_relative": float(relative_error[i])} for i, row in enumerate(rows)],
    }


def run(fixture_path):
    raw_fixture = fixture_path.read_bytes()
    if digest(raw_fixture) != FIXTURE_DIGEST:
        raise ValueError("fixture digest differs from the frozen B072 input")
    raw_parameters = PARAMETERS.read_bytes()
    parameters = json.loads(raw_parameters)
    if parameters["fixture_sha256"] != FIXTURE_DIGEST:
        raise ValueError("parameter receipt describes a different fixture")
    fixture = json.loads(raw_fixture)
    q = parameters["q"]
    scale = Fraction(2**34)
    eighth = Fraction(abs(128 * fixture["chebyshev"][8] / 9))
    raw_fourth = (scale**2 / q[5])**2
    h_scale = (raw_fourth / q[4]) * (raw_fourth / eighth / q[4]) / q[3] * scale / q[2]
    down_scale = scale * q[1] / h_scale
    diagonals, destinations = down_operands(np.asarray(fixture["w2"], dtype=np.complex128))
    selection = select_cost(diagonals)
    hidden = len(fixture["w1"])
    verify_geometry(hidden, selection)
    embedding = CanonicalEmbedding(SLOTS)
    prepared = {shift: embedding.quantized(embedding.coefficients(mask), float(down_scale))
                for shift, mask in diagonals.items()}
    calibration = evaluate(fixture, q, embedding, prepared, destinations, CALIBRATION)
    holdout = evaluate(fixture, q, embedding, prepared, destinations, HOLDOUT)
    return {
        "source_base": "a10add3f5b217256def28cb28dea48dd3d994d9b",
        "oracle_sha256": digest(Path(__file__).read_bytes()),
        "embedding_dependency_sha256": digest(Path("experiments/stories_ffn_striped_return_screen.py").read_bytes()),
        "fixture_sha256": FIXTURE_DIGEST,
        "parameter_receipt_sha256": digest(raw_parameters),
        "environment": {"machine": platform.machine(), "system": platform.system(),
                        "python": platform.python_version(), "numpy": np.__version__},
        "q": q, "p": parameters["p"], "ring_degree": 2 * SLOTS, "slots": SLOTS,
        "hidden": hidden, "groups": math.ceil(hidden / WIDTH), "width": WIDTH,
        "row_stride": ROW_STRIDE, "output_shifts": OUTPUT_SHIFTS,
        "down_placement_count": len(destinations), "down_diagonals": len(diagonals),
        "log_top_plaintext_scale": math.log2(q[6]), "log_down_plaintext_scale": math.log2(float(down_scale)),
        "exact_integer_geometry_and_bsgs": "passed",
        "modeled_cost": selection,
        "precision": {"calibration": calibration, "holdout": holdout},
        "proceed_to_encrypted_qualification": calibration["passes"] and holdout["passes"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(args.fixture), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
