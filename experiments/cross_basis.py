"""Exact same-direction auxiliary-factor removal and scalar counterexamples."""

import json
from collections import Counter


def center(value, modulus):
    residue = value % modulus
    return residue if residue <= modulus // 2 else residue - modulus


def test_removal():
    q, p0, factor = 21, 11, 5
    modulus, full = q * p0, q * p0 * factor
    signal, target = p0 * 3 * 2, -2
    hist = Counter()
    for mask in range(full):
        for error in [-1, 0, 1]:
            body = (factor * signal + error - mask * target) % full
            mask_residual = center(mask, factor)
            body_residual = center(body, factor)
            a = (mask - mask_residual) // factor
            b = (body - body_residual) // factor
            numerator = error - body_residual - target * mask_residual
            assert numerator % factor == 0
            residual = numerator // factor
            assert (b + a * target - signal) % modulus == residual % modulus
            assert 2 * factor * abs(residual) <= 2 * abs(error) + factor * (1 + abs(target))
            hist[residual] += 1

    scalar = center(pow(factor, -1, modulus), modulus)
    assert (factor * scalar - 1) % modulus == 0
    assert modulus - 1 <= factor * abs(scalar)
    assert factor * signal % modulus != signal
    q_inverse_only = 3
    assert (5 * q_inverse_only - 1) % 7 == 0
    assert (5 * q_inverse_only - 1) % 21 != 0
    return {
        "q": q, "p0": p0, "removed_factor": factor, "stored_modulus": full,
        "plain_limbs_signal": factor * signal % modulus, "desired_signal": signal,
        "full_inverse_unit_residual": scalar,
        "sharp_bound_witness": {"factor": 5, "modulus": 21, "scalar": -4},
        "signal_only_inverse_witness": {"factor": 5, "q": 7, "p0": 3, "scalar": q_inverse_only},
        "rounded_phase_checks": 3 * full,
        "rounded_residual_histogram": dict(sorted(hist.items())),
    }


if __name__ == "__main__":
    print(json.dumps(test_removal(), indent=2))
