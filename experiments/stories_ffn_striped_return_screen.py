"""Screen public CKKS operand scales for the Batch 071 ordinary FFN return."""

import argparse
import hashlib
import json
import math
import platform
from pathlib import Path

import numpy as np


SLOTS = 8192
BLOCK = 2048
WIDTH = 64
STRIDE = 32
SPLITS = tuple(range(10, 23))
CALIBRATION = tuple(range(16))
HOLDOUT = tuple(range(256, 272))
FIXTURE_DIGEST = "54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451"
PARAMETERS = Path("benchmarks/batch-069-single-query-qualification.json")


def digest(data):
    return hashlib.sha256(data).hexdigest()


class CanonicalEmbedding:
    def __init__(self, slots):
        self.degree = 2 * slots
        self.twist = np.exp(1j * np.pi * np.arange(self.degree) / self.degree)
        self.orbit = np.array([(pow(5, s, 2 * self.degree) - 1) // 2 for s in range(slots)])
        self.conjugate_orbit = self.degree - 1 - self.orbit
        if len(set(self.orbit) | set(self.conjugate_orbit)) != self.degree:
            raise ValueError("odd roots do not partition into the two slot orbits")

    def coefficients(self, values):
        evaluations = np.empty(self.degree, dtype=np.complex128)
        evaluations[self.orbit] = values
        evaluations[self.conjugate_orbit] = values.conj()
        coefficients = np.fft.fft(evaluations) * self.twist.conj() / self.degree
        if np.max(np.abs(coefficients.imag)) > 1e-13:
            raise ValueError("conjugate roots did not yield real polynomial coefficients")
        return coefficients.real

    def decode(self, coefficients):
        evaluations = np.fft.ifft(coefficients * self.twist) * self.degree
        return evaluations[self.orbit]

    def quantized(self, coefficients, scale):
        magnitudes = scale * np.abs(coefficients)
        if not np.isfinite(magnitudes).all() or np.max(magnitudes) >= 2**52:
            raise ValueError("operand coefficients exceed the exact binary64 integer range")
        # The pinned encoder uses uint64(abs(coefficient)*scale + 0.5).
        rounded = np.copysign(np.floor(magnitudes + 0.5), coefficients)
        return self.decode(rounded / scale)


def rotate(values, shift):
    return np.roll(values, -shift, axis=-1)


def folds(values, shifts):
    for shift in shifts:
        values = values + rotate(values, shift)
    return values


def diagonal_map(diagonals, values):
    result = np.zeros_like(values)
    for shift, diagonal in diagonals.items():
        result += diagonal * rotate(values, shift)
    return result


def down_diagonals(w2):
    diagonals = {}
    for destination, weights in enumerate(w2):
        for source, weight in enumerate(weights):
            output_slot = (source // WIDTH) * BLOCK + STRIDE * destination
            shift = (STRIDE * source - output_slot) % SLOTS
            if shift not in diagonals:
                diagonals[shift] = np.zeros(SLOTS, dtype=np.complex128)
            diagonals[shift][output_slot] = weight
    return diagonals


def scatter_operands():
    direct = {}
    for k in range(WIDTH):
        direct[31 * k] = np.zeros(SLOTS, dtype=np.complex128)
        direct[31 * k][k::BLOCK] = 1
    lane = np.arange(SLOTS) % BLOCK
    factored = {
        0: np.asarray(lane < STRIDE, dtype=np.complex128),
        992: np.asarray((STRIDE <= lane) & (lane < WIDTH), dtype=np.complex128),
    }
    return {"direct": direct, "factored": factored}


def scatter(operands, values, schedule):
    if schedule == "factored":
        values = folds(values, (31, 62, 124, 248, 496))
    return diagonal_map(operands, values)


def verify_scatter(direct, factored):
    # Test every input coordinate with a different exact integer, including wraparound.
    striped = np.zeros(SLOTS, dtype=np.int64)
    striped[::STRIDE] = np.arange(1, SLOTS // STRIDE + 1, dtype=np.int64)
    expected = np.zeros(SLOTS, dtype=np.int64)
    expected.reshape(-1, BLOCK)[:, :WIDTH] = striped[::STRIDE].reshape(-1, WIDTH)
    for schedule, masks in (("direct", direct), ("factored", factored)):
        integer_masks = {shift: values.real.astype(np.int64) for shift, values in masks.items()}
        if not np.array_equal(scatter(integer_masks, striped, schedule), expected):
            raise ValueError(f"{schedule} differs from exact sparse permutation")


def fixture_rows(fixture, indices):
    x = np.asarray(fixture["inputs"])[list(indices)]
    w1, w3, w2 = (np.asarray(fixture[key]) for key in ("w1", "w3", "w2"))
    gate_scale, step = fixture["gate_scale"], fixture["complex_step"]
    polynomial = fixture["antiderivative"]

    # The parity-swapped weights cancel the alternating source plane of period-64 X.
    weights = w1 / gate_scale + 1j * step * w3
    terms = x[:, None, :STRIDE] * weights[:, :STRIDE]
    terms += x[:, None, STRIDE:] * weights[:, STRIDE:]
    windows = np.zeros((len(indices), SLOTS), dtype=np.complex128)
    windows[:, :terms.shape[1] * STRIDE] = terms.reshape(len(indices), -1)
    gates = folds(windows, (1, 2, 4, 8, 16))
    target_gates = x @ w1.T / gate_scale + 1j * step * (x @ w3.T)
    gate_maximum = np.max(np.abs(gates[:, ::STRIDE][:, :w1.shape[0]] - target_gates))
    padded_maximum = np.max(np.abs(gates[:, ::STRIDE][:, w1.shape[0]:]))
    if max(gate_maximum, padded_maximum) >= 1e-12:
        raise ValueError("striped anchor formula does not reproduce the dense gates")
    activation = np.polynomial.chebyshev.chebval(gates, polynomial)
    hidden = np.polynomial.chebyshev.chebval(target_gates, polynomial)
    target = hidden.imag / step @ w2.T
    original_model = np.asarray(fixture["expected"])[list(indices)]
    return activation, target, original_model


def complete_result(scattered, step):
    full = folds(scattered, (2048, 4096, -64, -128, -256, -512, -1024))
    return full.imag / step


def measure(scattered, quantized_down, indices, target, original_model, step):
    result = complete_result(scattered, step)
    if not np.isfinite(result).all() or not np.isfinite(quantized_down).all():
        raise ValueError("nonfinite model output")
    error = result - np.tile(target, (1, SLOTS // WIDTH))
    model_error = np.linalg.norm(result[:, :WIDTH] - original_model, axis=1)
    model_norm = np.linalg.norm(original_model, axis=1)
    relative = model_error / np.maximum(model_norm, 2**-20)
    aggregate_relative = np.linalg.norm(model_error) / np.linalg.norm(model_norm)
    leakage = np.max(np.abs(quantized_down[:, np.arange(SLOTS) % STRIDE != 0].imag / step), axis=1)
    maximum = np.max(np.abs(error), axis=1)
    rms = np.sqrt(np.mean(error**2, axis=1))
    if not np.isfinite(np.concatenate((relative, maximum, rms, leakage, [aggregate_relative]))).all():
        raise ValueError("nonfinite model error")
    return {
        "maximum_absolute": float(max(maximum)),
        "aggregate_original_model_relative": float(aggregate_relative),
        "maximum_original_model_relative": float(max(relative)),
        "maximum_off_anchor_down_leakage": float(max(leakage)),
        "passes": bool(max(maximum) <= 5e-4 and aggregate_relative <= 0.05 and max(relative) <= 0.15),
        "rows": [
            {
                "index": row,
                "maximum_absolute": float(maximum[i]),
                "rms": float(rms[i]),
                "original_model_relative": float(relative[i]),
                "off_anchor_down_leakage": float(leakage[i]),
            }
            for i, row in enumerate(indices)
        ],
    }


def run(fixture_file):
    raw_fixture = fixture_file.read_bytes()
    if digest(raw_fixture) != FIXTURE_DIGEST:
        raise ValueError("fixture does not match the preregistered SHA-256 digest")
    fixture = json.loads(raw_fixture)
    parameter_receipt = PARAMETERS.read_bytes()
    parameters = json.loads(parameter_receipt)
    if parameters["fixture_sha256"] != FIXTURE_DIGEST:
        raise ValueError("parameter receipt describes a different fixture")
    q = parameters["q"]
    default = 2**34
    eighth = abs(128 * fixture["chebyshev"][8] / 9)
    raw_fourth = (default**2 / q[5])**2
    h_scale = (raw_fourth / q[4]) * (raw_fourth / eighth / q[4]) / q[3] * default / q[2]
    budget = default * q[1] / h_scale
    step = fixture["complex_step"]

    embedding = CanonicalEmbedding(SLOTS)
    mask_embedding = CanonicalEmbedding(BLOCK)
    witness = np.zeros(2 * SLOTS)
    witness[0:3] = [0.375, -0.5, 0.875]
    if not np.allclose(embedding.coefficients(embedding.decode(witness)), witness, atol=1e-14, rtol=0):
        raise ValueError("canonical slot/coefficient round trip failed")

    down = down_diagonals(fixture["w2"])
    down_coefficients = {shift: embedding.coefficients(values) for shift, values in down.items()}
    masks = scatter_operands()
    verify_scatter(masks["direct"], masks["factored"])
    mask_coefficients = {}
    for schedule, operands in masks.items():
        mask_coefficients[schedule] = {
            shift: mask_embedding.coefficients(values[:BLOCK]) for shift, values in operands.items()
        }
    block_mask = masks["factored"][992]
    for scale in (2**SPLITS[0], 2**SPLITS[-1]):
        repeated = np.tile(mask_embedding.quantized(mask_coefficients["factored"][992], scale), SLOTS // BLOCK)
        if not np.allclose(embedding.quantized(embedding.coefficients(block_mask), scale), repeated,
                           atol=1e-12, rtol=0):
            raise ValueError("periodic mask embedding differs from the full-ring embedding")

    def approximate_down(activation, scale):
        diagonals = {shift: embedding.quantized(values, scale) for shift, values in down_coefficients.items()}
        return diagonal_map(diagonals, activation)

    def approximate_scatter(quantized_down, scale, schedule):
        operands = {
            shift: np.tile(mask_embedding.quantized(values, scale), SLOTS // BLOCK)
            for shift, values in mask_coefficients[schedule].items()
        }
        return scatter(operands, quantized_down, schedule)

    def ideal_and_control(activation, indices, target, original_model):
        ideal_down = diagonal_map(down, activation)
        ideal_residual = {}
        for schedule, operands in masks.items():
            ideal = measure(scatter(operands, ideal_down, schedule), ideal_down, indices, target, original_model, step)
            ideal_residual[schedule] = ideal["maximum_absolute"]
            if ideal["maximum_absolute"] >= 1e-12:
                raise ValueError(f"{schedule} ideal output differs from dense FFN")
        control_down = approximate_down(activation, budget)
        control = measure(scatter(masks["direct"], control_down, "direct"),
                          control_down, indices, target, original_model, step)
        return ideal_residual, control

    activation, target, original = fixture_rows(fixture, CALIBRATION)
    ideal_calibration, control_calibration = ideal_and_control(activation, CALIBRATION, target, original)
    calibration = {schedule: [] for schedule in masks}
    for log_scale in SPLITS:
        scale = 2**log_scale
        quantized_down = approximate_down(activation, budget / scale)
        for schedule in masks:
            scattered = approximate_scatter(quantized_down, scale, schedule)
            metrics = measure(scattered, quantized_down, CALIBRATION, target, original, step)
            calibration[schedule].append({"log2_scatter_scale": log_scale, **metrics})
    chosen = {schedule: min(rows, key=lambda row: (row["maximum_absolute"], row["log2_scatter_scale"]))
              for schedule, rows in calibration.items()}

    activation, target, original = fixture_rows(fixture, HOLDOUT)
    ideal_holdout, control_holdout = ideal_and_control(activation, HOLDOUT, target, original)
    holdout = {}
    for schedule, selection in chosen.items():
        log_scale = selection["log2_scatter_scale"]
        scale = 2**log_scale
        quantized_down = approximate_down(activation, budget / scale)
        scattered = approximate_scatter(quantized_down, scale, schedule)
        metrics = measure(scattered, quantized_down, HOLDOUT, target, original, step)
        holdout[schedule] = {"log2_scatter_scale": log_scale, **metrics}
    passing = [schedule for schedule in ("factored", "direct")
               if chosen[schedule]["passes"] and holdout[schedule]["passes"]]
    return {
        "source_base": "a10add3f5b217256def28cb28dea48dd3d994d9b",
        "oracle_sha256": digest(Path(__file__).read_bytes()),
        "fixture_sha256": FIXTURE_DIGEST,
        "parameter_receipt_sha256": digest(parameter_receipt),
        "integer_sparse_permutation_check": "passed",
        "q": q,
        "p": parameters["p"],
        "ring_degree": 2 * SLOTS,
        "slots": SLOTS,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "machine": platform.machine(),
        "system": platform.system(),
        "operands": {"down_diagonals": len(down), "direct_scatter": len(masks["direct"]),
                     "factored_scatter": len(masks["factored"])},
        "log2_hidden_scale": math.log2(h_scale),
        "log2_total_operand_scale": math.log2(budget),
        "ideal_maximum_absolute": {"calibration": ideal_calibration, "holdout": ideal_holdout},
        "full_scale_down_and_ideal_scatter": {"calibration": control_calibration, "holdout": control_holdout},
        "calibration": calibration,
        "holdout": holdout,
        "passing_schedules": passing,
        "preferred_schedule": next(iter(passing), None),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(args.fixture), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
