"""Check exact address collisions for a B279 coefficient-extracted PBS."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil, floor, isqrt
from pathlib import Path
from random import Random


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/constructions/coefficient-address-rms-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
RECEIPT = ROOT / "benchmarks/coefficient-address-rms.json"
REFERENCE_SHA = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
Q0, Q1, Q2, K = 16580609, 9007199253921793, 1099511922689, 23034
D = 7 * (F(2**51*K, Q2)**2) * F(2**19, Q1)
FEATURE_VALUE = (F(1413, 1000), F(3999, 1000))
GATE = F(1, 2000)
SOURCE_DIMENSION = 8192


def coefficient_extraction():
    n, q = 8, 97
    rng = Random(279)
    for _ in range(16):
        body, mask, secret = [[rng.randrange(q) for _ in range(n)] for _ in range(3)]
        conv = body.copy()
        for i in range(n):
            for k in range(n):
                conv[(i+k) % n] += mask[i]*secret[k] * (-1 if i+k >= n else 1)
        for j in range(n):
            coefficients = [mask[j-k] if k <= j else -mask[n+j-k] for k in range(n)]
            assert (body[j] + sum(a*s for a, s in zip(coefficients, secret, strict=True)) - conv[j]) % q == 0
            assert sorted((j-k) % n for k in range(n)) == list(range(n))
    return {"seed": 279, "ring_degree": n, "modulus": q, "phase_checks": 16*n}


def cheb_direct(coefficients, x):
    previous, current = F(1), x
    value = coefficients[0]
    for c in coefficients[1:]:
        value += c * current
        previous, current = current, 2*x*current-previous
    return value


def address(word, n, m):
    return round(F(2*n*m*word, Q0))


def cell(bin_index, n, m):
    # Q0 is odd, so neither cell endpoint can be an integer word.
    return ceil(F((2*bin_index-1)*Q0, 4*n*m)), floor(F((2*bin_index+1)*Q0, 4*n*m))


def pair_at_each_end(n, m):
    max_word = floor(D)
    hi_index = address(max_word, n, m)
    assert 2*hi_index < n  # No two legal addresses are antipodes.
    if cell(hi_index, n, m)[1] > max_word:
        hi_index -= 1
    lo, hi = cell(hi_index, n, m)
    assert 0 < lo < hi <= max_word
    return [(-hi, -lo), (lo, hi)]


def same_address_slope_bound(pair, n, m, gamma, feature, poly):
    low, high = pair
    assert address(low, n, m) == address(high, n, m)
    e0, e1 = low / D, high / D
    # The real vector with this fixed coordinate and 63 equal coordinates
    # has exactly the intended energy when their squared magnitudes are positive.
    total_square = 9+7*e0-64*F(1, 100000)
    feature = min(feature, F(isqrt(floor(total_square*10**6)), 1000))
    remaining_square = total_square - feature**2
    assert remaining_square >= 0
    target_diff = cheb_direct(poly, e1) - cheb_direct(poly, e0)
    room = 2*GATE/(gamma*feature)
    return ((target_diff-room)/(e1-e0), (target_diff+room)/(e1-e0)), {
        "phase_words": list(pair), "address": address(low, n, m),
        "feature_zero": str(feature), "available_squared_energy_lower": str(remaining_square),
        "gain_difference_binary64_summary": float(target_diff),
        "necessary_slope_interval_floor_and_ceil_in_1e-9": [
            floor(10**9 * (target_diff-room)/(e1-e0)),
            ceil(10**9 * (target_diff+room)/(e1-e0)),
        ],
    }


def screen(n, m, gamma, polynomial):
    pairs = pair_at_each_end(n, m)
    assert len({hi-lo for lo, hi in pairs}) == 1
    checks = [same_address_slope_bound(pair, n, m, gamma, r, polynomial)
              for pair, r in zip(pairs, FEATURE_VALUE, strict=True)]
    lower = max(interval[0] for interval, _ in checks)
    upper = min(interval[1] for interval, _ in checks)
    return {"degree": n, "phase_multiplier": m, "phase_width_words": pairs[0][1] - pairs[0][0],
            "possible_with_constant_table_in_test": lower <= 0 <= upper,
            "possible_with_affine_correction_in_test": lower <= upper,
            "slope_gap_binary64_summary": float(lower-upper), "witnesses": [w for _, w in checks],
            # One rank-one GGSW gadget level includes 2 GLWE rows. Each row
            # stores one body after seeding, or two expanded polynomials.
            "seeded_bodies_only_B": SOURCE_DIMENSION * 2*n*8,
            "expanded_coefficients_B": SOURCE_DIMENSION * 4*n*8,
            "binary_layout_external_products_per_32": 32*SOURCE_DIMENSION}


def build():
    archive = ARCHIVE.read_bytes()
    assert sha256(archive).hexdigest() == REFERENCE_SHA
    ref = json.loads(archive)
    gamma = F(ref["gamma"][0])
    polynomial = [F(c) for c in ref["chebyshev"]]
    assert len(polynomial) == 16 and 0 < gamma
    return {"schema": "mollu/coefficient-address-rms/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b170_sha256": REFERENCE_SHA, "q0_q1_q2": [Q0, Q1, Q2], "k": K, "chart_scale": str(D),
            "feature_zero_gamma_binary64_as_rational": str(gamma), "gate": str(GATE),
            "extraction_phase": coefficient_extraction(),
            "rows": [screen(n, m, gamma, polynomial)
                     for m in (2, 4) for n in (4096, 8192, 16384, 32768, 65536)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    result = build()
    if parser.parse_args().verify:
        assert json.loads(RECEIPT.read_text()) == result
    print(json.dumps(result, indent=2, allow_nan=False))
