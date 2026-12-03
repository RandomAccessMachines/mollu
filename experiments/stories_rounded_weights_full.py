"""Checkpoint-dependent full-grid diagnostic for the rounded value fold."""

import argparse
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from experiments.stories_categorical_cubic import B102, archived, emit
from experiments.stories_field_bridge import digest
from experiments.stories_modular_attention import model_inputs, peak, round_dyadic


def scan(checkpoint, shift):
    integer_limit = (1 << 63) - 1
    divisor = 1 << shift
    denominator = 1 << (57 - shift)
    projected, gates, words = model_inputs(checkpoint)
    if (
        projected.shape != (8, 512, 64)
        or gates.shape != (8, 512, 512)
        or words.shape != gates.shape
    ):
        raise ValueError("unexpected checkpoint geometry")
    fixture = archived(B102)
    table = json.loads(fixture.read_bytes())
    rows = np.array(table["table"], dtype=np.int64)
    charts = words >> 35
    signed_origin = table["signed_origin"]
    low_rows = (charts - 10) // 8 - signed_origin
    high_rows = (charts + 10) // 8 - signed_origin
    if low_rows.min() < 0 or high_rows.max() >= len(rows):
        raise ValueError("address domain exceeds the archived table")
    spreads = int((high_rows - low_rows).max())
    gaps = round_dyadic(words, 31)
    scaled = np.rint(np.ldexp(projected, 13))
    if np.max(np.abs(scaled)) >= 1 << 53:
        raise OverflowError(
            "rounded unary state exceeds the exact integer conversion bound"
        )
    unary = scaled.astype(np.int64)
    factor_peak = max(peak(gaps) ** k << (9 * (3 - k)) for k in range(4))
    if (
        factor_peak + divisor >= integer_limit
        or factor_peak * 2 * peak(unary) + divisor >= integer_limit
    ):
        raise OverflowError("unrounded prepared weight exceeds the signed guard")
    factors = np.array([gaps**k << (9 * (3 - k)) for k in range(4)])
    row_norm = int(np.max(np.abs(rows), axis=0).sum())
    rounded_peak = peak(factors) * 2 * peak(unary) // divisor + 1
    mean_peak = peak(unary) << (44 - shift)
    if (
        max(8 * (row_norm * rounded_peak + mean_peak), 8 * (divisor // 2) * row_norm)
        >= integer_limit
    ):
        raise OverflowError("rounded fold or error audit exceeds the signed guard")

    count = projected.shape[1]
    mean_basis = projected.sum(axis=0)
    exact_gate = Fraction(1, 2000)
    lower_gate = float(np.nextafter(float(exact_gate), -np.inf))
    enclosed_peak = 0.0
    highest = lowest = rounding_peak = 0
    witness_error = Fraction(-1)
    witness = None
    for start in range(0, count, 16):
        i = slice(start, start + 16)
        reference = (mean_basis[i, None, :] + mean_basis[None, :, :]) * 0.5
        lower, upper, error_low, error_high = [
            np.zeros_like(reference, dtype=np.int64) for _ in range(4)
        ]
        for h in range(gaps.shape[0]):
            u, v = unary[h, i, None, :], unary[h, None, :, :]
            exact = factors[:, h, i, :, None] * (u - v)
            rounded = round_dyadic(exact, shift)
            residual = divisor * rounded - exact
            head_values, head_errors = [], []
            for step in range(spreads + 1):
                index = np.minimum(low_rows[h, i] + step, high_rows[h, i])
                coeffs = rows[index].transpose(2, 0, 1)[..., None]
                head_values.append((coeffs * rounded).sum(axis=0))
                head_errors.append((coeffs * residual).sum(axis=0))
            mean = (u + v) << (43 - shift)
            lower += mean + np.minimum.reduce(head_values)
            upper += mean + np.maximum.reduce(head_values)
            error_low += np.minimum.reduce(head_errors)
            error_high += np.maximum.reduce(head_errors)
            reference += (gates[h, i, :, None] - 0.5) * (
                projected[h, i, None, :] - projected[h, None, :, :]
            )

        if max(peak(lower), peak(upper)) >= 1 << 53 or not np.isfinite(reference).all():
            raise ValueError(
                "binary64 comparison lacks an exact dyadic or finite reference"
            )
        highest = max(highest, int(upper.max()))
        lowest = min(lowest, int(lower.min()))
        rounding_peak = max(rounding_peak, peak(error_low), peak(error_high))
        measured = np.maximum(
            np.abs(np.ldexp(lower.astype(float), shift - 57) - reference),
            np.abs(np.ldexp(upper.astype(float), shift - 57) - reference),
        )
        # Integer conversion and dyadic scaling are exact. Enclose the rounded subtraction.
        upper_error = float(np.nextafter(measured.max(), np.inf))
        enclosed_peak = max(enclosed_peak, upper_error)
        a, b, f = map(int, np.unravel_index(measured.argmax(), measured.shape))
        bounds = [int(lower[a, b, f]), int(upper[a, b, f])]
        target = float(reference[a, b, f])
        exact_error = max(
            abs(Fraction(x, denominator) - Fraction(target)) for x in bounds
        )
        if exact_error > witness_error:
            witness_error = exact_error
            witness = {
                "tokens": [start + a, b],
                "feature": f,
                "numerator_range": bounds,
                "target_binary64": target.hex(),
                "exact_error": str(exact_error),
            }
    return {
        "schema": "mollu/batch-129/full-grid-diagnostic/v1",
        "checkpoint_sha256": digest(checkpoint),
        "table_sha256": digest(fixture),
        "numpy": np.__version__,
        "shift": shift,
        "ordered_pairs": count**2,
        "features": projected.shape[2],
        "numerator_range": [lowest, highest],
        "required_centered_crt_product": 2 * max(-lowest, highest) + 1,
        "max_extra_rounding_error": str(Fraction(rounding_peak, 1 << 57)),
        "max_outward_error": str(Fraction(enclosed_peak)),
        "largest_reported_witness": witness,
        "passes_finite_gate": enclosed_peak <= lower_gate,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--shift", type=int, choices=(27, 28), required=True)
    args = parser.parse_args()
    emit(scan(args.checkpoint, args.shift))


if __name__ == "__main__":
    main()
