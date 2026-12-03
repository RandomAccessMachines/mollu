"""Exact B196 check for coefficientwise rounding of the shared B178 arrays."""

from fractions import Fraction
import json
from random import Random

from experiments.periodic_state_screen import (
    B166, B178, QK_FIXTURE, VALUE_FIXTURE, digest, exp_bounds, gap_data, nearest, read,
)
from experiments.smooth_affine_gain_screen import (
    FEATURE_GATE, GAIN_GATE, SHORT_WEIGHT, WORD_MODULUS, affine_word, bound_data,
    coarse_cells, safe_feature_bound,
)


RING_DEGREE = 1024
ERROR_CELLS = 63
GRID = 32768
MASK_TERMS = 3 * SHORT_WEIGHT
B195 = "benchmarks/batch-195-block-dither.json"
SOURCES = (
    B166, B178, B195, QK_FIXTURE, VALUE_FIXTURE, "experiments/periodic_state_screen.py",
    "experiments/smooth_affine_gain_screen.py", "experiments/shared_stochastic_mask.py",
    "experiments/quantized/stories_aligned_torus_test.go",
    "experiments/quantized/stories_packed_gain_slots_test.go",
    "experiments/quantized/stories_module_sign_return_test.go",
    "research/batches/196-shared-stochastic-mask-spec.md",
)


def stochastic_round(word, step, coin):
    quotient, remainder = divmod(word, step)
    return step * (quotient + (coin < remainder))


def scalar_checks():
    cases = 0
    for step in (1, 2, 3, 4, 8, 15, 32, 64):
        for word in range(-2 * step, 2 * step + 1):
            error_sum = 0
            for coin in range(step):
                rounded = stochastic_round(word, step, coin)
                assert stochastic_round(-word, step, step - 1 - coin) == -rounded
                assert stochastic_round(word + 3 * step, step, coin) == rounded + 3 * step
                assert rounded % step == 0 and abs(rounded - word) < step
                assert stochastic_round(0, step, coin) == 0
                error_sum += rounded - word
                cases += 1
            assert error_sum == 0
    return cases


def retained_positions():
    # The B178 projection maps coefficient 16*label + group into
    # coefficient label of the group's degree-1024 polynomial.
    labels = [sum(((ordinal >> digit) & 1) * 3**digit for digit in range(7))
              for ordinal in range(128)]
    labels = [label for label in labels if 16 * label + 14 < 16 * RING_DEGREE]
    expected = read(B195)["shared_coefficient_dither"]["original_masks"]
    counts = [min(len(labels), 256 - first) for first in range(0, 256, len(labels))]
    assert counts == [entry["positions"] for entry in expected]
    return [labels[:count] for count in counts]


def coordinates(position):
    for secret_index in range(MASK_TERMS):
        wraps, coefficient = divmod(position - secret_index, RING_DEGREE)
        yield coefficient, -1 if wraps else 1


def phase_checks(q, warmup_lanes):
    timed = retained_positions()
    # The planned B192/B195 warmup has one eight-head query.
    positions = [*timed, timed[0][:warmup_lanes]]
    seed = 196
    rng = Random(seed)
    step = WORD_MODULUS // GRID
    frames, selected_terms, wrapped_terms = 0, 0, 0
    for _ in range(8):
        choice = [rng.randrange(4) for _ in range(SHORT_WEIGHT)]
        support = [3 * j + value for j, value in enumerate(choice) if value < 3]
        for group in positions:
            # One public random coin vector and one rounded mask for this
            # whole ring. Bodies are rounded separately from the mask.
            mask = [affine_word(rng.randrange(-(q // 2), q // 2 + 1)) for _ in range(RING_DEGREE)]
            coins = [rng.randrange(step) for _ in range(RING_DEGREE)]
            rounded = [stochastic_round(a, step, u) for a, u in zip(mask, coins, strict=True)]
            for position in group:
                extraction = list(coordinates(position))
                assert len({i for i, _ in extraction}) == MASK_TERMS
                body = affine_word(rng.randrange(-(q // 2), q // 2 + 1))
                rounded_body = step * nearest(Fraction(body, step))
                original, quantized, residue = body, rounded_body, body - rounded_body
                for j in support:
                    i, sign = extraction[j]
                    u = coins[i] if sign > 0 else step - 1 - coins[i]
                    # Direct scalar extraction in the canonical torus
                    # representative checks the signed ring lift.
                    direct = stochastic_round((sign * mask[i]) % WORD_MODULUS, step, u)
                    assert direct % WORD_MODULUS == sign * rounded[i] % WORD_MODULUS
                    original += sign * mask[i]
                    quantized += sign * rounded[i]
                    residue += sign * (mask[i] - rounded[i])
                    wrapped_terms += sign < 0
                assert quantized % step == 0
                assert quantized + residue == original
                assert ((quantized % WORD_MODULUS) + residue) % WORD_MODULUS == original % WORD_MODULUS
                selected_terms += len(support)
                frames += 1
    return {
        "source_support_indices": MASK_TERMS, "ring_degree": RING_DEGREE,
        "timed_mask_counts": [len(group) for group in timed],
        "planned_warmup_lanes": warmup_lanes, "seed": seed, "packets": 8,
        "phase_checks": frames, "selected_terms": selected_terms, "wrapped_terms": wrapped_terms,
    }


def rounding_tail(lanes):
    # 528 * 2^40 = 2^49 * (33/32). Upper-bound log of the RHS
    # via the positive exponential series and log(1+x) <= x.
    assert 2 * lanes * 2**40 == 2**49 * Fraction(33, 32)
    ln2_upper = Fraction(347, 500)
    assert exp_bounds(ln2_upper, 7)[0] > 2
    log_threshold_upper = 49 * ln2_upper + Fraction(1, 32)
    exponent = 2 * (ERROR_CELLS - Fraction(1, 2))**2 / SHORT_WEIGHT
    assert exponent > log_threshold_upper
    return {
        "union_lanes": lanes, "selected_term_limit": SHORT_WEIGHT,
        "absolute_error_cells": ERROR_CELLS, "hoeffding_exponent": str(exponent),
        "log_threshold_upper": str(log_threshold_upper),
        "failure_bound_over_rounding_alone": str(Fraction(1, 2**40)),
    }


def clear_screen(gaps, rows, q, prior):
    _, affine_error = bound_data(q)
    screens = []
    for cells in (GRID // 2, GRID):
        delta = Fraction(64 * ERROR_CELLS, cells)
        gain = affine_error / 4 + delta**3 / 48
        feature, witness = safe_feature_bound(gaps, rows, gain)
        support = coarse_cells(gaps, cells, affine_error + delta)
        screens.append({
            "full_turn_cells": cells, "residue_bound_gap_units": str(delta),
            "gain_error_bound": str(gain), "gain_gate_margin": str(GAIN_GATE - gain),
            "weighted_feature_error_bound": str(feature), "worst_feature": witness,
            "passes_clear_bounds": gain <= GAIN_GATE and feature <= FEATURE_GATE
            and support["occupied_antipodal_pairs"] == 0, **support,
        })
    contract = prior["screen"]
    quadratic = next(row for row in contract["options"]
                     if row["Taylor_order"] == 2 and row["full_turn_cells"] == GRID)
    return {
        "profiles": screens,
        "b195_coefficientwise_dither_views": prior["shared_coefficient_dither"]["cohort_count"],
        "serial_kernel_interior_external_products_at_32768":
            quadratic["modeled_pinned_extended_interior_calls"],
        "unchanged_seeded_late_return_price": contract["unchanged_seeded_late_return_price"],
        "b168_complete_serialized_budget": contract["archived_b168_complete_serialized_key_bytes"],
    }


def main():
    fixture, values, prior, ingress = map(read, (QK_FIXTURE, VALUE_FIXTURE, B195, B178))
    for path in SOURCES:
        name = path.rsplit("/", 1)[-1]
        if name in ingress["source_sha256"]:
            assert digest(path) == ingress["source_sha256"][name]
    rows = [*values["pairs"], values["warmup"]]
    gaps = gap_data([*fixture["pairs"], fixture["warmup"]], read(B166)["phase_profile"])
    assert len(gaps) == 8 * len(rows) and len(rows) == 33
    result = {
        "schema": "mollu/batch-196/shared-stochastic-mask/v1",
        "scalar_rounding_cases": scalar_checks(),
        "signed_extraction": phase_checks(ingress["q_small"], 8),
        "tail": rounding_tail(len(gaps)),
        "screen": clear_screen(gaps, rows, ingress["q_small"], prior),
        "source_sha256": {name: digest(name) for name in SOURCES},
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
