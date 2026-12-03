"""Exact continuous B190 address and one-channel Taylor gain preflight."""

from fractions import Fraction
import json
from statistics import median

from experiments.periodic_state_screen import (
    B168, B178, PHASE_ERROR, QK_FIXTURE, VALUE_FIXTURE,
    ceil, center, digest, exp_bounds, exp_to_gain, floor, gap_data, nearest, read,
)


B166 = "benchmarks/batch-166-projected-full-raw.json"
B190 = "benchmarks/batch-190-affine-torus-address.json"
SOURCES = (B166, B168, B178, B190, QK_FIXTURE, VALUE_FIXTURE,
           "experiments/periodic_state_screen.py", "experiments/smooth_affine_gain_screen.py",
           "research/batches/192-smooth-affine-gain-spec.md")
SHORT_WEIGHT = 229
PERIOD = 1 << 17
P = 1 << 18
WORD_MODULUS = PERIOD * P
M = 273
D = 960
GRID = 16
GAIN_GATE = Fraction(9, 100000)
FEATURE_GATE = Fraction(1, 2000)


def bound_data(q):
    assert q - 1 == PERIOD * D * GRID and P - M * D == 64
    assert M * (D // 2) + 32 == P // 2
    carry = (SHORT_WEIGHT + 1) // 2
    grid_error = GRID * (SHORT_WEIGHT + 1) // 2
    gamma_limit = (SHORT_WEIGHT + 1) * (D // 2)
    lift = (Fraction(1, 2) + carry + grid_error) / (q - 1)
    reciprocal = Fraction((P - M * D) * gamma_limit, P * D * PERIOD)
    physical_gap_error = 64 * (PHASE_ERROR + lift + reciprocal)
    return {"maximum_lift": carry, "maximum_component_rounding_sum_q_units": grid_error,
            "maximum_signed_remainder_sum": gamma_limit,
            "incoming_phase_turn_guard": str(PHASE_ERROR), "modulus_scale_conversion_turns": str(lift),
            "reciprocal_approximation_turns": str(reciprocal), "combined_real_gap_error": str(physical_gap_error)}, physical_gap_error


def gain_bounds(x):
    interval = tuple(exp_to_gain(s) for s in exp_bounds(abs(x), 128))
    return (-interval[1], -interval[0]) if x < 0 else interval


def coarse_cells(gaps, cells, radius):
    active = set()
    for g in gaps:
        real = Fraction(g.word, 1 << 40)
        lo = ceil((real - radius) * cells / 64)
        hi = floor((real + radius) * cells / 64)
        active.update(a % cells for a in range(lo, hi + 1))
    antipodes = sum((a + cells // 2) % cells in active for a in active) // 2
    return {"occupied_coarse_cells_in_sufficient_guard": len(active), "occupied_antipodal_pairs": antipodes}


def safe_feature_bound(gaps, rows, gain_error):
    assert len(gaps) == 8 * len(rows)
    largest = Fraction(0)
    witness = None
    for lane, row in enumerate(rows):
        group = gaps[8 * lane:8 * lane + 8]
        assert all(g.tokens == tuple(row["tokens"]) for g in group)
        scale = 1 << 60
        outward = [(Fraction(floor(scale * g.targets[0]), scale), Fraction(ceil(scale * g.targets[1]), scale)) for g in group]
        for j, y in enumerate(row["real_target"]):
            lo = hi = Fraction(0)
            for h, (g_lo, g_hi) in enumerate(outward):
                u, v = row["u"][h][j], row["v"][h][j]
                a, b = sorted((Fraction(u + v, 2) + (u - v) * gain for gain in
                              (g_lo - gain_error, g_hi + gain_error)))
                lo += a
                hi += b
            error = max(abs(lo / (1 << 13) - Fraction(y)), abs(hi / (1 << 13) - Fraction(y)))
            if error > largest:
                largest = error
                witness = {"tokens": row["tokens"], "feature": j, "lane_including_warmup": lane}
    return largest, witness


def affine_word(a):
    v = nearest(Fraction(a, GRID))
    c = nearest(Fraction(v, D))
    return P * c + M * (v - D * c)


def coarse_witness(gaps, q, cells, degree):
    h = WORD_MODULUS // cells
    assert h == P or h % (2 * P) == 0
    public_mask = (D * GRID // 2) if h == P else (h // (2 * P)) * D * GRID
    affine_mask = affine_word(public_mask)
    assert 0 < affine_mask <= h // 2 and nearest(Fraction(affine_mask, h)) == 0
    # One chosen bit in each block; one centered coefficient sign orientation.
    for gap in gaps:
        wanted = nearest(Fraction(q * gap.word, 1 << 46))
        assert abs(Fraction(wanted, q) - Fraction(gap.word, 1 << 46)) <= PHASE_ERROR
        for sign in (1, -1):
            mask = sign * public_mask
            body = center(wanted - SHORT_WEIGHT * mask, q)
            coarse = nearest(Fraction(affine_word(body), h))
            x0 = Fraction(64 * center(coarse, cells), cells)
            real = Fraction(64 * center(affine_word(body) + SHORT_WEIGHT * affine_word(mask), WORD_MODULUS), WORD_MODULUS)
            delta = real - x0
            assert abs(delta) <= Fraction(115 * 64, cells)

            def taylor(s):
                slope = Fraction(1, 4) - s * s
                return s + slope * delta * (1 - s * delta if degree == 2 else 1)

            # The read polynomial in s is monotone on [-1/2,1/2] here.
            assert 1 - abs(delta) - delta**2 / 4 > 0
            out = [taylor(y) for y in gain_bounds(x0)]
            miss = max(out[0] - gap.targets[1], gap.targets[0] - out[1])
            if miss > GAIN_GATE:
                return dict(gap.id(), public_body=body, repeated_public_mask=mask,
                            active_secret_blocks=SHORT_WEIGHT, nominal_q_phase=wanted,
                            coarse_gap=str(x0), dyadic_residual_gap=str(delta), continuous_gap=str(real),
                            absolute_error_lower_bound_f60=floor((1 << 60) * miss),
                            affine_mask_word=sign * affine_mask, coarse_half_cell_word=h // 2)
    return None


def price(b168, b178, degree, cells):
    material = [{x["name"]: x["bytes"] for x in block["published_keys"]} for block in b178["blocks"]]
    assert all(keys == material[0] for keys in material)
    keys = material[0]
    brk = keys["stock_uint2_brk"]
    ingress = sum(size for name, size in keys.items() if name != "stock_uint2_brk" and not name.startswith("destination_"))
    reference = [next(arm for arm in draw if arm["arm"] == "shared_weighted") for draw in b168["draws"]]
    budget, = {arm["key_bank"]["bytes"] for arm in reference}
    assert brk == 40 + 687 * 4**2 * 512 * 8
    chunks = cells // (2 * 512)
    assert chunks > 1
    # Where both rotations are nonzero, pinned interior blocks touch all chunks.
    products = 256 * (687 - 6) * chunks
    n = 16384
    used_level = degree + 2  # depth 2/3 plus the value product
    bit_ciphertexts = 3 * -(-SHORT_WEIGHT // (8192 // 256))
    selector = bit_ciphertexts * n * (used_level + 1) * 8
    rotation = n * (used_level + 1) * (used_level + 2) * 8
    relin = n * used_level * (used_level + 1) * 8
    subtotal = brk + ingress + selector
    return {"B168_complete_serialized_budget_bytes": budget,
            "B168_complete_process_cpu_median_ns_diagnostic": int(median(arm["packet"]["online_process_cpu_ns"] for arm in reference)),
            "B178_ingress_serialized_bytes": ingress, "one_B178_BRK_serialized_bytes": brk,
            "direct_enlarged_LUT_BRK_serialized_bytes": 40 + (brk - 40) * chunks,
            "extended_LUT_chunks_per_lane": chunks, "pinned_extended_interior_external_products_all_lanes": products,
            "minimum_initial_residue_level": used_level, "issued_padded_selector_ciphertexts": bit_ciphertexts,
            "optimistic_one_poly_selector_coeff_bytes": selector,
            "stock_BRK_ingress_selectors_subtotal_bytes": subtotal,
            "optimistic_one_poly_cost_one_rotate_at_input_level": rotation,
            "optimistic_one_poly_cost_first_relin_after_rescale": relin,
            "partial_total_bytes_including_one_rotate_and_one_relin": subtotal + rotation + relin,
            "reduction_to_match_B168_before_coarse_value_return_bytes": subtotal + rotation + relin - budget,
            "actual_coarse_CKKS_return_bytes": None, "actual_online_cpu_ns": None}


def late_residue_price(quadratic_price):
    n, q_low, q_gain = 16384, 2, 4
    residual = quadratic_price["issued_padded_selector_ciphertexts"] * n * (q_low + 1) * 8
    folding = n * (q_low + 1) * (q_low + 2) * 8
    head = 3 * n * 2 * 8
    wide_return = n * (q_gain + 1) * (q_gain + 2) * 8
    shared = (quadratic_price["B178_ingress_serialized_bytes"] + quadratic_price["one_B178_BRK_serialized_bytes"]
              + quadratic_price["optimistic_one_poly_cost_first_relin_after_rescale"])
    subtotal = shared + residual + folding + head
    reference = quadratic_price["B168_complete_serialized_budget_bytes"]
    assert subtotal < reference < subtotal + wide_return
    return {"residue_input_level": q_low, "coarse_gain_and_value_input_level": q_gain,
            "priced_seeded_selector_coeff_bytes": residual, "priced_one_seeded_Q2_rotate_coeff_bytes": folding,
            "priced_three_seeded_Q0_head_rotates_coeff_bytes": head,
            "optimistic_subtotal_before_return_bytes": subtotal, "remaining_headroom_before_return_bytes": reference - subtotal,
            "one_modeled_seeded_Q4_switch_coeff_bytes": wide_return,
            "partial_subtotal_with_one_modeled_return_bytes": subtotal + wide_return}


def main():
    source, b168, b178, qk, values = [read(x) for x in (B166, B168, B178, QK_FIXTURE, VALUE_FIXTURE)]
    q = b178["q_small"]
    archived = read(B190)
    selection = archived["symmetric_before_extraction"]["selection"]
    assert (archived["q"], archived["coarsening_grid"], archived["reduced_divisor"]) == (q, GRID, D)
    assert (1 << selection["shift"], selection["multiplier"], selection["bias"]) == (P, M, 32)
    assert digest(QK_FIXTURE) == b178["fixture_sha256"] == b168["fixture_sha256"] == source["fixture_sha256"]
    assert digest(VALUE_FIXTURE) == qk["b132_sha256"]
    gaps = gap_data(qk["pairs"] + [qk["warmup"]], source["phase_profile"])
    rows = values["pairs"] + [values["warmup"]]
    phase_bounds, phase_error = bound_data(q)
    results = []
    for degree, grid in ((2, 1 << 15), (2, 1 << 16), (1, 1 << 16), (1, 1 << 17), (1, 1 << 18)):
        delta = Fraction(115 * 64, grid)
        assert Fraction(max(abs(g.word) for g in gaps), 1 << 40) + phase_error + delta < 32
        remainder = delta**3 / 48 if degree == 2 else delta**2 / 20
        gain_error = phase_error / 4 + remainder
        feature_error, feature_witness = safe_feature_bound(gaps, rows, gain_error)
        candidate = {"Taylor_order": degree, "full_turn_cells": grid, "real_residue_gap_bound": str(delta),
                     "Taylor_remainder_bound": str(remainder), "combined_gain_error_bound": str(gain_error),
                     "full_weighted_feature_error_bound": str(feature_error), "maximum_bound_feature": feature_witness,
                     "meets_gain_bound": gain_error <= GAIN_GATE, "meets_feature_bound": feature_error <= FEATURE_GATE,
                     "coarse_LUT_support_check": coarse_cells(gaps, grid, phase_error + delta),
                     "pricing": price(b168, b178, degree, grid)}
        if candidate["meets_gain_bound"] and candidate["meets_feature_bound"]:
            assert not candidate["coarse_LUT_support_check"]["occupied_antipodal_pairs"]
        if gain_error > GAIN_GATE:
            candidate["synthetic_failure_in_actual_guard"] = coarse_witness(gaps, q, grid, degree)
        results.append(candidate)
    assert results[0]["synthetic_failure_in_actual_guard"] is not None
    assert results[1]["meets_gain_bound"] and results[1]["meets_feature_bound"]
    output = {"schema": "mollu/batch-192/smooth-affine-gain-screen/v1",
              "source_sha256": {p: digest(p) for p in SOURCES}, "guarded_gaps": len(gaps),
              "weighted_features": 64 * len(rows), "protected_phase_basis": [q, b178["aux_p"]],
              "phase_error_bound": phase_bounds, "screen": results,
              "separate_late_residue_value_fold_price": late_residue_price(results[1]["pricing"])}
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
