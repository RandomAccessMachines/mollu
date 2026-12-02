"""Replay the frozen output-aware integer quartic screen from Batch 062."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments import stories_ffn_exact_basis as basis
from experiments import stories_ffn_integrated as integrated
from experiments import stories_ffn_interval as interval
from experiments import stories_ffn_screen as screen
from experiments.rns_joint import is_prime


SCALES = ((16, 32, 64), (16, 64, 128), (32, 32, 128),
          (32, 64, 128), (64, 32, 128), (32, 64, 256))
CAP_PROFILES = (((32, 64, 128), (49, 50)), ((32, 64, 256), (47, 48)))
RIDGES = (1e-6, 1e-3, 1e-2, 1e-1)
RESERVE = (0.04, 0.12)
ACCURACY = (0.05, 0.15)
ORDER = 2 * 8192
GATE_RADIUS = 5
CALIBRATION_SHA = "029eafb9435496427447848555424de9f32230e96c6ecc95407c99e75f75949c"
FRESH_SHA = "b571212125b6efa1e6bab622730da5588bba66f090be401b5bd5ffe6950b2c7d"
PROMPTS = Path("research/fixtures/stories260k-ffn-054-prompts.json")
PROMPT_SHA = "b4af584d9f020851b4a03ae0e0ac5b89d3a8727d732f4066ed439cb86f388d00"
FREEZE_EVIDENCE = {
    "uncoupled_calibration": "1f3a1ad1e3b864675356da0916b02fc96633927bb74b36004d7c9c3b050e759f",
    "joint_two_arm_lock": "31a3daa3934a7fcc5c49ac02363c6ff1c2fda1ae47c10ee4995ed5d8e026bba6",
    "first_heldout_replay": "dcf875bd8a384da551cba2108edc28e6a163e5089e252b4c16bdb506e8c0bf58",
}


def width_witness(words, centers):
    centered = words - centers
    row, column = np.unravel_index(np.argmax(np.abs(centered)), words.shape)
    value = centered[row, column]
    return 2 * abs(value) + 1, {
        "row": int(row), "coordinate": int(column),
        "center": str(centers[column]), "centered_integer": str(value),
    }


def integer_projection(x, weights):
    x_bound = max(abs(int(x.min())), abs(int(x.max())))
    weight_bound = max(abs(int(weights.min())), abs(int(weights.max())))
    if x_bound * weight_bound * x.shape[1] > np.iinfo(np.int64).max:
        raise ValueError("integer projection could overflow")
    return x @ weights.T


def exact(projected, codes, denominator, scales):
    x, w1, w3, w2 = projected
    sx, sg, sw = scales
    constant, quadratic, quartic = codes
    gate = integer_projection(x, w1).astype(object)
    up = integer_projection(x, w3).astype(object)
    square = gate**2
    numerator = square * (square - 1)
    odd, remainder = divmod(denominator, 2 * sx * sg)
    if remainder or np.any(numerator % 12):
        raise ValueError("the gate basis is not integral")
    activation = constant + odd * gate + quadratic * square + quartic * (numerator // 12)

    channel_divisors = []
    for j, (gate_row, up_row) in enumerate(zip(w1, w3, strict=True)):
        step = math.gcd(*map(int, gate_row))
        # For a degree-four integer-valued polynomial, five consecutive
        # evaluations determine the fixed divisor on the gate lattice.
        values = [constant[j] + g * odd + quadratic[j] * g**2
                  + quartic[j] * (g**2 * (g**2 - 1) // 12)
                  for g in (step * i for i in range(5))]
        channel_divisors.append(math.gcd(*values) * math.gcd(*map(int, up_row)))
    contents = [math.gcd(*(int(weight) * divisor
                           for weight, divisor in zip(row, channel_divisors, strict=True)))
                for row in w2]
    output = (up * activation) @ w2.T.astype(object)
    if any(not content for content in contents) or np.any(output % contents):
        raise ValueError("the fixed divisor does not divide the output")
    estimate = output.astype(float) / (denominator * sx * sw**2)
    return output // contents, contents, estimate


def fits(gate, up, down, reference, ridge, top_step=None):
    norm = np.maximum(np.linalg.norm(reference, axis=1), 2**-20)
    importance = np.ones(len(reference))
    t = gate / GATE_RADIUS
    terms = np.stack((up, up * t**2, up * t**4), axis=1)
    flat = terms.reshape(len(terms), -1)
    base = (up * (gate / 2)) @ down.T
    gram_down = np.tile(down.T @ down, (3, 3))
    prior = cheb.cheb2poly(cheb.chebinterpolate(interval.even_silu, 4))[::2]
    prior = np.repeat(prior, gate.shape[1])

    for step in range(5):
        weight = importance / norm
        weighted = flat * weight[:, None]
        gram = (weighted.T @ weighted) * gram_down
        output_residual = ((reference - base) * weight[:, None]) @ down
        rhs = ((terms * weight[:, None, None]) * output_residual[:, None, :]).sum(axis=0).ravel()
        penalty = ridge * np.maximum(np.diag(gram), 1e-12)
        gram[np.diag_indices_from(gram)] += penalty
        rhs += penalty * prior
        if top_step is None:
            coefficients = np.linalg.solve(gram, rhs).reshape(3, -1)
            top_codes = None
            changes = 0
            prediction = base + np.einsum("rtj,tj->rj", terms, coefficients) @ down.T
        else:
            coefficients, top_codes, changes = compensated_fit(gram, rhs, top_step, gate.shape[1])
            prediction = base + np.sum(terms * coefficients[None, :, :], axis=1) @ down.T
        if step < 4:
            row_error = np.linalg.norm(prediction - reference, axis=1) / norm
            next_weight = (0.15 + (row_error / np.max(row_error))**2)**1.5
            importance = next_weight if top_step is None else np.sqrt(importance * next_weight)
        yield coefficients, top_codes, changes


def compensated_fit(gram, rhs, top_step, channels):
    cut = 2 * channels
    lower = np.linalg.solve(gram[:cut, :cut],
                            np.column_stack((gram[:cut, cut:], rhs[:cut])))
    lower_map, intercept = lower[:, :-1], lower[:, -1]
    schur = gram[cut:, cut:] - gram[cut:, :cut] @ lower_map
    schur = (schur + schur.T) / 2
    target = rhs[cut:] - gram[cut:, :cut] @ intercept
    top = np.rint(np.linalg.solve(schur, target) / top_step).astype(np.int64)
    initial_top = top.copy()
    residual = target - schur @ (top * top_step)
    diagonal = np.diag(schur)
    for _ in range(4):
        for channel in range(channels):
            change = round(float(residual[channel] / (diagonal[channel] * top_step)))
            top[channel] += change
            residual -= (change * top_step) * schur[:, channel]
    lower = (intercept - lower_map @ (top * top_step)).reshape(2, -1)
    return np.vstack((lower, top * top_step)), top, int(np.count_nonzero(initial_top != top))


def continuous_codes(coefficients, unit):
    constant, quadratic, quartic = [[Fraction(float(v)) for v in row] for row in coefficients]
    return (constant, [b / unit**2 + c / unit**4 for b, c in zip(quadratic, quartic, strict=True)],
            [c * 12 / unit**4 for c in quartic])


def compensate_codes(coefficients, top_codes, denominator, unit):
    constant, quadratic = ([Fraction(float(v)) for v in row] for row in coefficients[:2])
    return np.array((
        [round(denominator * v) for v in constant],
        [round(denominator * v / unit**2 + Fraction(int(a), 12))
         for v, a in zip(quadratic, top_codes, strict=True)],
        list(map(int, top_codes)),
    ), dtype=object)


def pack_profile(projected, codes, exponent, scales, ridge, step, reference, changes):
    words, contents, estimate = exact(projected, codes, 1 << exponent, scales)
    centers = (words.min(axis=0) + words.max(axis=0)) // 2
    required, witness = width_witness(words, centers)
    return {
        "scales": list(scales), "ridge": ridge, "step": step, "exponent": exponent,
        "changed_quartic_codes": changes, "calibration": integrated.metrics(estimate, reference, RESERVE),
        "calibration_width": str(required), "calibration_width_witness": witness,
        "codes": [[str(a) for a in row] for row in codes],
        "contents": list(map(str, contents)),
        "centers": list(map(str, centers)),
    }, estimate


def select(candidates):
    _, winner = min(enumerate(candidates), key=lambda row: (
        int(row[1]["calibration_width"]),
        integrated.score_ratio(row[1]["calibration"], RESERVE), row[0],
    ))
    return winner


def calibrate(path):
    manifest, digest, capture, weights = screen.read_capture(path)
    if digest != CALIBRATION_SHA:
        raise ValueError("changed frozen calibration")
    rows = {name: values[:integrated.NCAL] for name, values in capture.items()}
    _, _, _, reference, _ = screen.reference(rows, weights)
    candidate_primes = []
    for prime in range((1 << 36) - ORDER + 1, 1 << 35, -ORDER):
        if is_prime(prime):
            candidate_primes.append(prime)
            if len(candidate_primes) == 2:
                break
    capacity = math.prod(candidate_primes)

    uncoupled, compensated = [], []
    inside_count = 0
    for scales in SCALES:
        sx, sg, sw = scales
        projected = basis.quantize_projection(rows["x"], weights, scales)
        x, w1, w3, w2 = projected
        integer_gate = integer_projection(x, w1)
        gate = integer_gate / (sx * sg)
        up, down = integer_projection(x, w3) / (sx * sw), w2 / sw
        square = integer_gate.astype(float)**2
        features = np.array((up, up * square, up * (square * (square - 1) / 12)))
        odd = (up * (gate / 2)) @ down.T
        for ridge in RIDGES:
            for step, (coefficients, _, _) in enumerate(fits(gate, up, down, reference, ridge)):
                normalized = continuous_codes(coefficients, GATE_RADIUS * sx * sg)
                for exponent in range((2 * sx * sg).bit_length() - 1, 56):
                    denominator = 1 << exponent
                    codes = np.array([[round(denominator * value) for value in term]
                                      for term in normalized], dtype=object)
                    hidden = np.einsum("trj,tj->rj", features, codes.astype(float) / denominator)
                    approximation = odd + hidden @ down.T
                    if not integrated.metrics(approximation, reference, RESERVE)["passes"]:
                        continue
                    profile, estimate = pack_profile(
                        projected, codes, exponent, scales, ridge, step, reference, 0,
                    )
                    if np.max(np.abs(estimate - approximation)) > 1e-9 or not profile["calibration"]["passes"]:
                        raise ValueError("exact code disagrees with the calibration screen")
                    profile["continuous_coefficients"] = coefficients.tolist()
                    uncoupled.append(profile)
                    break
    for scales, exponents in CAP_PROFILES:
        sx, sg, sw = scales
        projected = basis.quantize_projection(rows["x"], weights, scales)
        x, w1, w3, w2 = projected
        gate = integer_projection(x, w1) / (sx * sg)
        up, down = integer_projection(x, w3) / (sx * sw), w2 / sw
        unit = GATE_RADIUS * sx * sg
        for exponent in exponents:
            denominator = 1 << exponent
            top_step = unit**4 / (12 * denominator)
            for ridge in RIDGES:
                for step, (coefficients, top, changes) in enumerate(
                    fits(gate, up, down, reference, ridge, top_step),
                ):
                    codes = compensate_codes(coefficients, top, denominator, unit)
                    profile, _ = pack_profile(projected, codes, exponent, scales, ridge, step, reference, changes)
                    if int(profile["calibration_width"]) <= capacity:
                        inside_count += 1
                        if profile["calibration"]["passes"]:
                            compensated.append(profile)
    return {
        "schema": "mollu/batch-062/quartic-calibration/v1",
        "capture_sha256": digest, "weights_sha256": manifest["weights"]["sha256"],
        "reserve": list(RESERVE), "heldout_gate": list(ACCURACY),
        "largest_36_bit_primes": list(map(str, candidate_primes)),
        "two_field_capacity": str(capacity),
        "uncoupled_calibration_passes": len(uncoupled),
        "uncoupled_joint_passes": sum(int(p["calibration_width"]) <= capacity for p in uncoupled),
        "compensated_profiles": sum(len(exponents) for _, exponents in CAP_PROFILES) * len(RIDGES) * 5,
        "compensated_in_cap": inside_count, "compensated_joint_passes": len(compensated),
        "arms": {"uncoupled": select(uncoupled), "compensated": select(compensated)},
    }


def evaluate(lock, path):
    manifest, digest, capture, weights = screen.read_capture(path, PROMPTS, PROMPT_SHA)
    if (lock["schema"] != "mollu/batch-062/quartic-calibration/v1"
            or lock["capture_sha256"] != CALIBRATION_SHA or digest != FRESH_SHA
            or manifest["weights"]["sha256"] != lock["weights_sha256"]):
        raise ValueError("changed calibration, held-out split or model weights")
    rows = {name: values[integrated.NCAL:] for name, values in capture.items()}
    _, _, _, reference, _ = screen.reference(rows, weights)
    arms = {}
    for name, profile in lock["arms"].items():
        scales = profile["scales"]
        sx, sg, sw = scales
        projected = basis.quantize_projection(rows["x"], weights, scales)
        codes = np.array([[int(a) for a in row] for row in profile["codes"]], dtype=object)
        words, contents, estimate = exact(projected, codes, 1 << profile["exponent"], scales)
        if list(map(str, contents)) != profile["contents"]:
            raise ValueError("held-out output divisors changed")
        required, witness = width_witness(words, list(map(int, profile["centers"])))
        combined = max(int(profile["calibration_width"]), required)
        error = integrated.metrics(estimate, reference, ACCURACY)
        x, w1, w3, w2 = projected
        gate = integer_projection(x, w1) / (sx * sg)
        up, down = integer_projection(x, w3) / (sx * sw), w2 / sw
        ideal = (up * gate / (1 + np.exp(-gate))) @ down.T
        mathematical = integrated.metrics(ideal, reference, ACCURACY)
        controls = {"true_silu_with_same_quantized_maps": mathematical}
        if "continuous_coefficients" in profile:
            c0, c2, c4 = profile["continuous_coefficients"]
            t = gate / GATE_RADIUS
            continuous = (up * (gate / 2 + c0 + c2 * t**2 + c4 * t**4)) @ down.T
            controls["unrounded_fit_with_same_quantized_maps"] = integrated.metrics(
                continuous, reference, ACCURACY,
            )
        omitted = {"codes", "contents", "centers", "continuous_coefficients"}
        code_digest = sha256(json.dumps([profile[k] for k in ("codes", "contents", "centers")],
                                        separators=(",", ":")).encode()).hexdigest()
        arms[name] = {
            **{key: value for key, value in profile.items() if key not in omitted},
            "integer_program_sha256": code_digest, "heldout": error, "controls": controls,
            "heldout_width": str(required), "heldout_width_witness": witness,
            "combined_width": str(combined), "combined_bits": combined.bit_length(),
            "within_two_36_bit_fields": combined <= int(lock["two_field_capacity"]),
        }
    return {
        **{key: value for key, value in lock.items() if key not in {"arms", "schema"}},
        "schema": "mollu/batch-062/output-aware-integer-quartic/v1",
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "checkpoint_sha256": manifest["model"]["checkpoint_sha256"],
        "tokenizer_sha256": manifest["model"]["tokenizer_sha256"],
        "heldout_capture_sha256": digest,
        "heldout_trace_sha256": manifest["trace"]["sha256"],
        "heldout_positions": len(reference),
        "original_freeze_sha256": FREEZE_EVIDENCE, "arms": arms,
    }


def self_test():
    scales = (2, 2, 2)
    denominator = 256
    projected = tuple(np.array(matrix) for matrix in (
        [[-2], [1], [3]], [[-3], [2]], [[5], [-4]], [[6, 2], [-2, 4]],
    ))
    codes = np.array(((3, -2), (1, -2), (7, -5)), dtype=object)
    words, contents, _ = exact(projected, codes, denominator, scales)
    x, w1, w3, w2 = projected
    for i, input_row in enumerate(x):
        for j, down in enumerate(w2):
            value = Fraction(0)
            for channel in range(len(codes[0])):
                g, u = int(input_row[0] * w1[channel, 0]), int(input_row[0] * w3[channel, 0])
                constant, quadratic, quartic = codes[:, channel]
                term = constant + 32 * g + (quadratic - Fraction(quartic, 12)) * g**2
                term += Fraction(quartic, 12) * g**4
                value += int(down[channel]) * u * term
            if value != words[i, j] * contents[j]:
                raise ValueError("rational monomials disagree with the factorial numerator")
    centers = (words.max(axis=0) + words.min(axis=0)) // 2
    required, _ = width_witness(words, centers)
    if required != max(2 * max(abs(int(v - center)) for v in column) + 1
                       for column, center in zip(words.T, centers, strict=True)):
        raise ValueError("the centered integer width changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    lock = sub.add_parser("calibrate")
    lock.add_argument("capture", type=Path)
    lock.add_argument("--out", type=Path, required=True)
    review = sub.add_parser("evaluate")
    review.add_argument("lock", type=Path)
    review.add_argument("heldout", type=Path)
    review.add_argument("--check", type=Path)
    sub.add_parser("self-test")
    args = parser.parse_args()
    if args.mode == "self-test":
        self_test()
    elif args.mode == "calibrate":
        raw = (json.dumps(calibrate(args.capture), indent=2, allow_nan=False) + "\n").encode()
        with args.out.open("xb") as f:
            f.write(raw)
        print(sha256(raw).hexdigest())
    else:
        receipt = evaluate(json.loads(args.lock.read_bytes()), args.heldout)
        if args.check is not None:
            archived = json.loads(args.check.read_bytes())
            screen.check_value({k: v for k, v in receipt.items() if k != "environment"},
                               {k: v for k, v in archived.items() if k != "environment"},
                               "integer quartic replay")
        print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
