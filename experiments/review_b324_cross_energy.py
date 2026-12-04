"""Independent exploratory exact check of the factorized cross energy."""

import argparse
import json
from itertools import product
from math import gcd, isqrt
from pathlib import Path

from experiments.review_b324_energy_bands import (
    B170_SHA, B219_SHA, EPS64, FIT, GROUPS, PERTURB, Q, RELEASE, energy_band, load,
    owner_factors, physical_rows, quantized, require, summarize_eligible,
)


RECEIPT = Path(__file__).resolve().parents[1] / "benchmarks" / "batch-324-cross-energy-exploratory.json"
FINE = (11, 13)
FINE_BITS = sum(FINE)


def cross_word(u, v, align):
    factor = [a * 2 - align * b for a, b in zip(u, v, strict=True)]
    coarse_norm = sum(x*x for x in v)
    word = sum(a*b for a, b in zip(v, factor, strict=True))
    defect = sum((a-align*b)**2 for a, b in zip(u, v, strict=True))
    require(word * align == sum(x*x for x in u) - defect, "incorrect factored correction")
    return word, coarse_norm, max(map(abs, factor)), defect


def grant_free_factors(words, profiles, max_fine, factor_peak):
    def result(pair, n, group):
        selected = [words[pair][q] for q in group]
        hi, lo = max(selected), min(selected)
        divisor = gcd(*(word - lo for word in selected)) or 1
        width = 1 + (hi - lo) // divisor
        # Give the ordinary two-limb model free auxiliary factors and an
        # interval anchor, no prime gaps and a free compatible cross join.
        t_floor = max(width, 1 + 2 * max(max_fine, factor_peak[pair]))
        q_min = 1 + 2 * (isqrt(78 * t_floor**4 * n * 16**2 - 1) + 1)
        total = q_min.bit_length()
        q0 = max(t_floor.bit_length(), total - 61)
        frames = 4 * 8192 // n + 2
        return {
            "pair": pair,
            "mixed_energy": FINE_BITS + sum(pair),
            "code_width": width,
            "difference_gcd": divisor,
            "t_floor": t_floor,
            "minimum_q0_bits": q0,
            "minimum_total_bits": total,
            "optimistic_bytes": n // 4 * (frames * total + q0),
        }

    return {
        group: {
            endpoint: {
                str(n): result(tuple(pair[:2]), n, GROUPS[group])
                for n in (4096, 8192)
            }
            for endpoint, screen in profiles[group].items()
            if (pair := screen["min_code_width_pair"]) is not None
        }
        for group in GROUPS
    }


def fixed_error_controls(profile, energy_words, slopes, truths, transport):
    """Report outward fitted, model and transported chart error envelopes."""
    scale = 1 << (FINE_BITS + sum(profile))
    inverse_scale = 1 << 128
    errors = [[], [], []]
    for q, word in enumerate(energy_words):
        energy = Q(word, scale)
        ratio = 64 * inverse_scale**2 / (energy + EPS64)
        inverse = isqrt(ratio.numerator // ratio.denominator)
        endpoints = Q(inverse, inverse_scale) - PERTURB, Q(inverse + 1, inverse_scale) + PERTURB
        for i, reference in enumerate(truths[q]):
            error, feature = max(
                (abs(slope * g - target), f)
                for f, (slope, target) in enumerate(zip(slopes[q], reference, strict=True))
                for g in endpoints
            )
            errors[i].append((error, [q, feature]))
        low, high = transport[q][0]
        worst = max(abs(energy - (low + 7 * FIT)), abs(energy - (high - 7 * FIT))) / 7
        errors[2].append((worst, [q]))

    def summarize(errors):
        err, witness = max(errors)
        return {"upper_bound_in_1e-12": -(-err.numerator * 10**12 // err.denominator), "row_feature": witness}

    return dict(zip(("fitted", "model", "chart_transport"), map(summarize, errors), strict=True))


def replay():
    rows, model = load()
    factors = [owner_factors(row) for row in rows]
    gamma, truths, transport = physical_rows(rows, model, factors)
    fine = [quantized(*row, *FINE) for row in factors]
    slopes = [[g * Q(x, 1 << FINE_BITS) for x, g in zip(row, gamma, strict=True)] for row in fine]
    tables = {"transport": transport}
    for name, allowance in (("exact", Q(0)), ("perturbed", PERTURB)):
        tables[name] = [energy_band(row, ref, allowance) for row, ref in zip(slopes, truths, strict=True)]
    roster = [pair for pair in product(range(14), repeat=2) if sum(pair) <= 22]
    cross, direct, peak, defect = {}, {}, {}, {}
    for pair in roster:
        coarse = [quantized(*row, *pair) for row in factors]
        cases = [cross_word(u, v, 1 << (FINE_BITS - sum(pair))) for u, v in zip(fine, coarse, strict=True)]
        cross[pair] = [row[0] for row in cases]
        direct[pair] = [row[1] for row in cases]
        peak[pair] = max(row[2] for row in cases)
        defect[pair] = max(row[3] for row in cases)
    fixed = summarize_eligible([RELEASE], cross, tables, lambda pair: FINE_BITS + sum(pair))
    cross_results = summarize_eligible(roster, cross, tables, lambda pair: FINE_BITS + sum(pair))
    max_fine = max(abs(x) for row in fine for x in row)
    slices = {}
    for fd in (12, 13):
        subset = [pair for pair in roster if pair[1] == fd]
        screens = summarize_eligible(subset, cross, tables, lambda pair: FINE_BITS + sum(pair))
        slices[f"F{fd}"] = {
            "profile_count": len(subset),
            "screens": screens,
            "free_ingress_floor": grant_free_factors(cross, screens, max_fine, peak),
        }
    return {
        "schema": "mollu-b324-exploratory-factored-cross-energy/v1",
        "b170_sha256": B170_SHA,
        "b219_sha256": B219_SHA,
        "numerator_profile": FINE,
        "coarse_profile_count": len(roster),
        "direct_coarse_square": summarize_eligible(roster, direct, tables),
        "factored_cross": cross_results,
        "factored_cross_free_ingress": grant_free_factors(cross, cross_results, max_fine, peak),
        "shared_difference_retrospective_slices": slices,
        "fixed_error_controls_including_inverse_perturbation": {
            f"F{p[0]}/F{p[1]}": fixed_error_controls(p, cross[p], slopes, truths, transport)
            for p in ((5, 7), (5, 12), (4, 13), RELEASE)
        },
        "fixed_release_cross": {
            "profile": RELEASE,
            "screens": fixed,
            "worst_energy_defect": str(Q(defect[RELEASE], 1 << (2 * FINE_BITS))),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    text = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(text == RECEIPT.read_text(), "exploratory B324 cross-energy replay differs")
    else:
        print(text, end="")
