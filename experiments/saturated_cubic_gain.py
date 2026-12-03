"""Outward-enclosed approximate signed table and cubic gain preflight."""

from fractions import Fraction
from functools import cache
from hashlib import sha256
import json

from experiments.block_dither_screen import B192
from experiments.periodic_state_screen import (
    B166, B178, QK_FIXTURE, VALUE_FIXTURE, ceil, center, digest, exp_bounds, floor, gap_data, nearest, read,
)
from experiments.shared_stochastic_mask import B195
from experiments.smooth_affine_gain_screen import (
    FEATURE_GATE, GAIN_GATE, bound_data, gain_bounds, safe_feature_bound,
)


B196 = "benchmarks/batch-196-shared-stochastic-mask.json"
F20 = 1 << 20
ENOUGH_SATURATION = Fraction(137, 10)
TABLE_GATE = Fraction(1, 800_000)
INTERVAL_SCALE = 1 << 60
SOURCES = (
    B166, B178, B192, B195, B196, QK_FIXTURE, VALUE_FIXTURE,
    "experiments/block_dither_screen.py", "experiments/periodic_state_screen.py", "experiments/shared_stochastic_mask.py",
    "experiments/smooth_affine_gain_screen.py", "experiments/saturated_cubic_gain.py",
    "research/batches/198-saturated-cubic-spec.md",
)


@cache
def signed_gain_interval(x):
    lo, hi = gain_bounds(x)
    return Fraction(floor(lo * INTERVAL_SCALE), INTERVAL_SCALE), Fraction(ceil(hi * INTERVAL_SCALE), INTERVAL_SCALE)


def coarse_support(gaps, cells, radius):
    occupied = set()
    for gap in gaps:
        x = Fraction(gap.word, 1 << 40)
        assert abs(x) + radius < 32  # No wrap at the chosen real cut.
        lo, hi = ceil((x - radius) * cells / 64), floor((x + radius) * cells / 64)
        occupied.update(i % cells for i in range(lo, hi + 1))
    return occupied


def table_screen(occupied, cells):
    half = cells // 2
    antipodes = []
    codes = [0] * half
    worst, witness = Fraction(0), None
    for a in sorted({i % half for i in occupied}):
        pair = [i for i in (a, a+half) if i in occupied]
        xs = [Fraction(64 * center(i, cells), cells) for i in pair]
        intervals = [signed_gain_interval(x) for x in xs]
        if len(pair) == 2:
            antipodes.append(min(map(abs, xs)))
            code = F20 // 2
        else:
            lo, hi = intervals[0]
            sign = 1 if pair[0] < half else -1
            code = sign * nearest(F20 * (lo + hi) / 2)
        assert abs(code) <= F20 // 2
        codes[a] = code
        for i, (lo, hi) in zip(pair, intervals, strict=True):
            value = Fraction(code if i < half else -code, F20)
            bound = max(abs(value-lo), abs(value-hi))
            if bound > worst:
                worst, witness = bound, i
    minimum = min(antipodes, default=Fraction(32))
    return worst, {
        "occupied_coarse_cells": len(occupied), "occupied_antipodal_pairs": len(antipodes),
        "minimum_absolute_gap_in_antipodal_pairs": str(minimum),
        "passes_analytic_saturation_domain": minimum >= ENOUGH_SATURATION,
        "outward_table_error": str(worst), "worst_table_cell": witness,
        "half_table_F20_sha256": sha256(json.dumps(codes, separators=(",", ":")).encode()).hexdigest(),
    }


def error_screen(gaps, rows, cells, error_cells, phase):
    delta = Fraction(64 * error_cells, cells)
    table_error, table = table_screen(coarse_support(gaps, cells, phase + delta), cells)
    # For g''''=4*y*(1/4-y*y)*(1-6*y*y), the first factor
    # has squared maximum 1/27, and the last factor is at most 1.
    assert Fraction(1, 27) < Fraction(1, 25)
    lipschitz = 1 + delta + delta**2 / 2 + delta**3 / 3
    residual = delta**4 / 120
    gain = phase / 4 + residual + lipschitz * max(table_error, TABLE_GATE)
    feature, witness = safe_feature_bound(gaps, rows, gain)
    return {
        "full_turn_cells": cells, "residue_bound_gap_units": str(delta),
        "cubic_remainder_bound": str(residual), "coarse_gain_lipschitz_bound": str(lipschitz),
        "total_gain_bound": str(gain), "gain_gate_margin": str(GAIN_GATE - gain),
        "weighted_feature_error_bound": str(feature), "worst_bounded_feature": witness,
        "passes_clear_bounds": table["passes_analytic_saturation_domain"] and table_error <= TABLE_GATE
        and gain <= GAIN_GATE and feature <= FEATURE_GATE, **table,
    }


def price(b192, b196):
    late = b196["screen"]["unchanged_seeded_late_return_price"]
    prior = next(row["pricing"] for row in b192["screen"]
                 if row["Taylor_order"] == 2 and row["full_turn_cells"] == 65536)
    unit = 16384 * 8
    selector = prior["issued_padded_selector_ciphertexts"] * (3+1) * unit
    fold = (3+1) * (3+2) * unit
    added = selector + fold - late["priced_seeded_selector_coeff_bytes"] - late["priced_one_seeded_Q2_rotate_coeff_bytes"]
    subtotal = late["optimistic_subtotal_before_return_bytes"] + added
    return {
        "residual_input_level": 3, "coarse_value_input_level": 4,
        "stock_shape_selector_bytes": selector, "stock_shape_fold_rotation_bytes": fold,
        "increase_over_quadratic_subtotal": added, "partial_subtotal_before_return": subtotal,
        "partial_subtotal_with_one_modeled_return": subtotal + late["one_modeled_seeded_Q4_switch_coeff_bytes"],
        "b168_complete_serialized_budget": b196["screen"]["b168_complete_serialized_budget"],
        "pinned_extended_interior_calls_at_16384":
            b196["screen"]["serial_kernel_interior_external_products_at_32768"] // 2,
    }


def main():
    data, values, b196, source = map(read, (QK_FIXTURE, VALUE_FIXTURE, B196, B166))
    rows = values["pairs"] + [values["warmup"]]
    gaps = gap_data(data["pairs"] + [data["warmup"]], source["phase_profile"])
    assert len(gaps) == 8 * len(rows) == b196["tail"]["union_lanes"]
    assert exp_bounds(ENOUGH_SATURATION, 18)[0] > 799999
    _, phase = bound_data(read(B178)["q_small"])
    profiles = [error_screen(gaps, rows, cells, b196["tail"]["absolute_error_cells"], phase)
                for cells in (8192, 16384)]
    stock = price(read(B192), b196)
    assert not profiles[0]["passes_clear_bounds"] and profiles[1]["passes_clear_bounds"]
    assert stock["partial_subtotal_before_return"] > stock["b168_complete_serialized_budget"]
    result = {
        "schema": "mollu/batch-198/saturated-cubic-gain/v1", "conditional_rounding": b196["tail"],
        "table_error_gate": str(TABLE_GATE), "profiles": profiles, "optimistic_key_price": stock,
        "source_sha256": {name: digest(name) for name in SOURCES},
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
