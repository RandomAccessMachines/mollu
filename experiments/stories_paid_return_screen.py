"""Exact layout, carry and raw-material screen for the ordinary cubic return."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, comb, factorial, prod
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
ARCHIVES = {
    "b089": BENCHMARKS / "batch-089-two-token-lut.json",
    "b094": BENCHMARKS / "batch-094-masked-multivalue-raw.json",
    "b095": BENCHMARKS / "batch-095-factored-gap-control.json",
    "b097": BENCHMARKS / "batch-097-interleaved-cubic-fixture.json",
    "b099": BENCHMARKS / "batch-099-cubic-joint-noise.json",
}

WORD_BITS = 64
M = 1 << WORD_BITS
CKKS_N = 32768
SOURCE_N = 1024
ROWS = 32
OUTPUT_LEVEL = 14
AFFINE_LEVEL = 19
MIB = 1 << 20


def packed_ct_bytes(level):
    return 16 * CKKS_N * (level + 1)


def switch_bytes(level):
    return packed_ct_bytes(level) * (level + 2)


def budget(b089, b095, raw):
    cap = b089["counterfactual_raw_cap_comparison"]
    native = cap["native_key_caps"]
    retained = {"relinearization": 17, "rotation_8": 16, "rotation_16": 16, "rotation_32": 16}
    if set(native) != set(retained) or min(native.values()) != b095["input_q_level_after_gap_dot"]:
        raise ValueError("wrong ingress geometry")
    if (native["relinearization"] != b095["relinearization_family_cap_set_by_ingress_q_level"]
            or b095["degree"] != CKKS_N or b095["ordinary_successor_q_level"] != 11):
        raise ValueError("wrong CKKS control")
    gross = sum(switch_bytes(level) - switch_bytes(retained[key]) for key, level in native.items())
    banks = {str(digit): 4 * 820 * digit * SOURCE_N * 8 for digit in (2, 3)}
    if any(draw["serialized_key_bytes"] != banks["2"] + 40 for draw in raw["draws"]):
        raise ValueError("unexpected two-digit observed key payload or serialization")
    return {
        "native_caps": native,
        "retained_caps": retained,
        "gross_before_torus_bytes": gross,
        "lookup_bank_raw_bytes": banks,
        "both_bridge_limits_bytes": {digits: gross - size for digits, size in banks.items()},
        "two_digit_lookup_gadget_words": 32 * banks["2"] // 8,
        "ckks_odd_degree47_gadget_words": b095["stock_odd_degree47"]["modeled_native_gadget_row_words"],
    }


def rotation_key_delta(level_by_offset, retained):
    return sum(
        switch_bytes(level) - switch_bytes(retained.get(f"rotation_{offset}", -1))
        for offset, level in level_by_offset.items()
    )


def bs_gs_costs(retained):
    rows = []
    for baby in range(1, ROWS + 1):
        babies = list(range(1, baby))
        giants = list(range(baby, ROWS, baby))
        fold = [ROWS << j for j in range((SOURCE_N // ROWS).bit_length() - 1)]
        # Optimistic late fold pays only Q19 keys for those rotations.
        caps = {**{index: AFFINE_LEVEL + 1 for index in babies + giants},
                **{index: AFFINE_LEVEL for index in fold}}
        keys = rotation_key_delta(caps, retained)
        rows.append({
            "baby_width": baby,
            "baby_rotations": babies,
            "giant_rotations": giants,
            "late_fold_rotations": fold,
            "slot_plaintext_products": ROWS,
            "encrypted_secret_publication_bytes": packed_ct_bytes(AFFINE_LEVEL + 1),
            "rotation_caps": caps,
            "incremental_rotation_key_bytes": keys,
            "new_total_before_periodic_bytes": keys + packed_ct_bytes(AFFINE_LEVEL + 1),
            "rotation_gadget_words": sum(switch_bytes(level) // 8 for level in caps.values()),
        })
    return min(rows, key=lambda row: (row["new_total_before_periodic_bytes"], row["rotation_gadget_words"]))


def transposed_costs(retained, bridge_limits):
    results = []
    for phase_level in range(AFFINE_LEVEL, AFFINE_LEVEL + 4):
        candidates = []
        for bits in range(1, 10):
            width = 1 << bits
            chunks = SOURCE_N // width
            fold = [ROWS << step for step in range(bits)]
            secret_bytes = chunks * packed_ct_bytes(phase_level + 1)
            switch_delta = rotation_key_delta({ROWS: phase_level}, retained)
            relin_delta = switch_bytes(phase_level) - switch_bytes(retained["relinearization"])
            deferred_delta = switch_bytes(phase_level - 1) - switch_bytes(retained["relinearization"])
            before_relin = secret_bytes + switch_delta
            candidates.append({
                "chunk_width": width,
                "chunk_count": chunks,
                "slot_plaintext_products": chunks,
                "encrypted_secret_publication_bytes": secret_bytes,
                "direct_fold_offsets": fold,
                "direct_fold_rotation_key_delta_bytes": rotation_key_delta(
                    {offset: phase_level for offset in fold}, retained
                ),
                "reuse_stride32_key_delta_bytes": switch_delta,
                "reuse_rotation_invocations": sum(offset // ROWS for offset in fold),
                "reuse_rotation_gadget_words": (width - 1) * switch_bytes(phase_level) // 8,
                "reuse_material_before_periodic_bytes": before_relin,
                "reuse_material_with_relinearization_bytes": before_relin + relin_delta,
                "reuse_material_with_deferred_first_relinearization_bytes": before_relin + deferred_delta,
            })

        def fastest_eligible(key, limit):
            eligible = [c for c in candidates if c[key] <= limit]
            return min(eligible, key=lambda c: c["reuse_rotation_invocations"]) if eligible else None

        results.append({
            "packed_secret_q_level": phase_level + 1,
            "affine_output_q_level": phase_level,
            "chain_prefix_archived": phase_level + 1 <= 20,
            "degree_doubling_depth_to_q14": phase_level - OUTPUT_LEVEL,
            "maximum_scalar_degree": 1 << (phase_level - OUTPUT_LEVEL),
            "direct_two_chunk_case": candidates[-1],
            "reuse_candidates": candidates,
            "fastest_reuse_under_gross_both_bridges_limit": {
                digits: {
                    mode: fastest_eligible(key, limit)
                    for mode, key in (
                        ("before_periodic", "reuse_material_before_periodic_bytes"),
                        ("with_relinearization", "reuse_material_with_relinearization_bytes"),
                        ("with_deferred_relinearization", "reuse_material_with_deferred_first_relinearization_bytes"),
                    )
                } for digits, limit in bridge_limits.items()
            },
        })
    return results


def rot(values, offset):
    offset %= len(values)
    return values[offset:] + values[:offset]


def fold_rows(values, width):
    for exponent in range(width.bit_length() - 1):
        values = [x + y for x, y in zip(values, rot(values, ROWS << exponent), strict=True)]
    return values


def exact_slot_packing(baby):
    # Signed public affine examples exercise every coordinate and padding boundary.
    secret = [int((7 * i + i // 11) % 17 < 8) for i in range(SOURCE_N)]
    masks = [[((13 + row) * j * j + (11 - row) * j + row ** 3) % 127 - 63
              for j in range(SOURCE_N)] for row in range(ROWS)]
    bodies = [3 * row - 55 for row in range(ROWS)]
    expected = [
        body + sum(z * a for z, a in zip(secret, mask, strict=True))
        for mask, body in zip(masks, bodies, strict=True)
    ]
    diagonals = [[masks[i % ROWS][(i + shift) % SOURCE_N] for i in range(SOURCE_N)] for shift in range(ROWS)]
    rotated_babies = [rot(secret, i) for i in range(baby)]
    accum = [0] * SOURCE_N
    for giant in range(0, ROWS, baby):
        group = [0] * SOURCE_N
        for b, shifted in enumerate(rotated_babies[:ROWS - giant]):
            diagonal = rot(diagonals[giant + b], -giant)
            group = [x + y * z for x, y, z in zip(group, diagonal, shifted, strict=True)]
        accum = [x + y for x, y in zip(accum, rot(group, giant), strict=True)]
    recovered = fold_rows(accum, SOURCE_N // ROWS)
    if [x + bodies[i % ROWS] for i, x in enumerate(recovered)] != expected * (SOURCE_N // ROWS):
        raise ValueError("rectangular BSGS indexing disagrees")
    checked = []
    for bits in range(1, 10):
        width = 1 << bits
        slot_products = [
            sum(secret[base + col] * masks[row][base + col]
                for base in range(0, SOURCE_N, width))
            for col in range(width) for row in range(ROWS)
        ]
        recovered = fold_rows(slot_products, width)
        if [x + bodies[i % ROWS] for i, x in enumerate(recovered)] != expected * width:
            raise ValueError("transposed chunk indexing disagrees")
        checked.append(width)
    return {"chunk_widths_checked": checked, "bs_gs_baby_width_checked": baby, "exact_row_values": expected}


def strong_carry_witness(radius):
    values = []
    for carry in range(-radius, radius + 1):
        if carry > 0:
            mask = [M // 2 - 1] * (2 * carry) + [2 * carry]
        else:
            mask = [-M // 2] * (-2 * carry)
        if sum(mask) != carry * M or any(not -M // 2 <= x < M // 2 for x in mask):
            raise ValueError("invalid centered support witness")
        for target in (-M // 4, M // 4):
            lifted = target + sum(mask)
            centered = (lifted + M // 2) % M - M // 2
            if target != centered or (lifted - target) // M != carry:
                raise ValueError("carry arithmetic disagrees")
            values.append([str(Fraction(lifted, M)), str(Fraction(target, M))])
    return {
        "maximum_active_positions_needed": 2 * radius + 1,
        "required_polynomial_degree_for_real_error_below_quarter": len(values) - 1,
        "sorted_lifted_and_target_pairs": values,
    }


def uniform_sum_left_tail(weight, bound):
    point = Fraction(bound) + Fraction(weight, 2)
    if point <= 0:
        return Fraction(0)
    if point >= weight:
        return Fraction(1)
    numerator, denominator = point.numerator, point.denominator
    terms = (comb(weight, j) * (numerator - j * denominator) ** weight
             for j in range(numerator // denominator + 1))
    signed_sum = sum((-1) ** j * term for j, term in enumerate(terms))
    return Fraction(signed_sum, factorial(weight) * denominator ** weight)


def mask_tail_model(weight, carry_radius):
    centre = Fraction(carry_radius) + Fraction(1, 2)
    real_tail = sum(uniform_sum_left_tail(weight, -centre + sign * Fraction(1, 4)) for sign in (-1, 1))
    # Coupling every lattice point with its 1/M-wide uniform cell shifts the sum by at most h/M.
    # A convolution with a unit-interval uniform density still has density bounded by one.
    discretization = Fraction(2 * weight, M)
    return {
        "weight": weight,
        "radius": carry_radius,
        "quarter_phase_independent_lattice_probability_dyadic_interval_units": [
            int(max(real_tail - discretization, 0) * M),
            ceil(min(real_tail + discretization, 1) * M),
        ],
    }


def selected_alternations(points, amplitude):
    selected = []
    for point in sorted(points):
        if abs(point[1]) < amplitude:
            continue
        if not selected or (point[1] > 0) != (selected[-1][1] > 0):
            selected.append(point)
    if any(a[0] >= b[0] for a, b in zip(selected, selected[1:])):
        raise ValueError("non-strict sample ordering")
    return selected


def strongest_small_degree_witness(points, degree):
    # The number of sign runs never increases upon deleting points.
    amplitudes = sorted({abs(phase) for _, phase, *_ in points if phase})
    lo, hi = 0, len(amplitudes)
    selected = None
    while lo < hi:
        midpoint = (lo + hi) // 2
        attempt = selected_alternations(points, amplitudes[midpoint])
        if len(attempt) >= degree + 2:
            selected = attempt
            lo = midpoint + 1
        else:
            hi = midpoint
    return selected or []


def pointwise_budget(b099):
    grid = b099["upward_projection_grid"]
    clear = Fraction(b099["exact_clear_budget"]["clear_feature_error"])
    projections = b099["projected_results"]
    condition = Fraction(projections["future_1024-2"]["upper_dyadic_units"], grid)
    gain = Fraction(projections["unit_common_gain"]["upper_dyadic_units"], grid)
    return (Fraction(1, 2000) - clear - condition) / gain


def smaller_return_options(base_prime, maximum_weight, b094):
    # The pinned default key switch reuses the first 820 mask coordinates.
    prefix = b094["input_lwe_dimension"]
    sigma = Fraction(b094["input_noise_stddev"])
    if prefix != 820 or b094["block_size"] != 4:
        raise ValueError("wrong stock torus key-switch profile")
    remaining = SOURCE_N - prefix
    base, digits = 32, 3
    variance = (Fraction(remaining, 24 * base ** (2 * digits))
                + remaining * sigma * sigma * digits * base * base / 12)
    return {
        "default_tfhe_prefix_target_dimension": prefix,
        "default_tfhe_switch_base_and_digits": [base, digits],
        "default_tfhe_switch_raw_key_bytes": remaining * digits * (prefix + 1) * 8,
        "default_tfhe_switch_heuristic_torus_variance": str(variance),
        "single_q1_modulus": base_prime,
        "single_q1_proportional_normalized_phase_rounding_upper": str(Fraction(maximum_weight + 1, 2 * base_prime)),
        "single_q1_phase_to_scale2_real_decode_scale": str(Fraction(base_prime, 2)),
    }


def observed_carries(raw, fixture, b099):
    if raw["schema"] != "mollu/batch-102/categorical-cubic/v1" or raw["modes"] != ["nearest", "mean", "adaptive"]:
        raise ValueError("wrong raw lookup cohort")
    if (raw["degree"], raw["digits"], raw["base_bits"]) != (SOURCE_N, 2, 15):
        raise ValueError("wrong torus parameter sizes")
    if [draw["draw"] for draw in raw["draws"]] != list(range(4)):
        raise ValueError("expected four independent key draws")
    caps = b099["lane_caps_torus_words"]["future_1024-2"]
    shifts = fixture["torus_shifts"]
    probes = {probe["label"]: probe["gap_word"] for probe in fixture["probes"]}
    error = pointwise_budget(b099)
    degree = 1 << (AFFINE_LEVEL - OUTPUT_LEVEL)
    summaries = {}
    for mode_index, mode in enumerate(raw["modes"]):
        pooled = []
        draws = []
        for draw in raw["draws"]:
            points = []
            all_carries = []
            if {probe["label"] for probe in draw["probes"]} != set(probes):
                raise ValueError("cohort and fixture labels differ")
            for probe in draw["probes"]:
                row = probe["modes"][mode_index]
                p = row["sample_phases"]
                k = row["lift_carries"]
                if len(p) != 4 or len(k) != 4 or any(not -M // 2 <= phase < M // 2 for phase in p):
                    raise ValueError("invalid source phase rows")
                all_carries.extend(k)
                if abs(row["coarse_address"] - (probes[probe["label"]] >> 35)) > 10:
                    continue
                if any(abs(phase - (word << shift)) > cap
                       for phase, word, shift, cap in zip(p, row["table_words"], shifts, caps, strict=True)):
                    continue
                points.extend((carry * M + phase, phase, draw["draw"], probe["label"], lane)
                              for lane, (phase, carry) in enumerate(zip(p, k, strict=True)))
            if not points:
                raise ValueError("no qualified carry witnesses")
            lane_zero = [point for point in points if point[-1] == 0]
            pooled.extend(lane_zero)
            strong_lane_shared = strongest_small_degree_witness(points, degree)
            draws.append({
                "draw": draw["draw"],
                "source_key_weight": draw["source_key_weight"],
                "all_output_carry_min": min(all_carries),
                "all_output_carry_max": max(all_carries),
                "all_output_count": len(all_carries),
                "all_output_outside_radius7": sum(abs(carry) > 7 for carry in all_carries),
                "qualified_probe_count": len(lane_zero),
                "lane_zero_alternating_sign_count_at_budget": len(selected_alternations(lane_zero, int(M * error) + 1)),
                "shared_four_lane_alternations_at_budget": len(selected_alternations(points, int(M * error) + 1)),
                "shared_four_lane_d32_failure_below_error": (
                    str(Fraction(min(abs(point[1]) for point in strong_lane_shared), M))
                    if strong_lane_shared else None
                ),
            })
        observed = strongest_small_degree_witness(pooled, degree)
        summaries[mode] = {
            "draws": draws,
            "pooled_lane_zero_alternations_at_budget": len(selected_alternations(pooled, int(M * error) + 1)),
            "pooled_lane_zero_d32_failure_below_error": (
                str(Fraction(min(abs(point[1]) for point in observed), M)) if observed else None
            ),
            "pooled_lane_zero_alternations_witness": [
                {"draw": draw, "probe": label, "lifted_over_M": str(Fraction(x, M)), "target_over_M": str(Fraction(y, M))}
                for x, y, draw, label, _ in observed
            ],
        }
    return {"normalized_phase_error_budget": str(error), "modes": summaries}


def receipt(fixture_path, raw_path):
    paths = {**ARCHIVES, "b102_fixture": fixture_path, "b102_raw": raw_path}
    blobs = {name: p.read_bytes() for name, p in paths.items()}
    sha = {name: sha256(blob).hexdigest() for name, blob in blobs.items()}
    data = {name: json.loads(blob) for name, blob in blobs.items()}
    b089, b094, b095, b097, b099, fixture, raw = (data[name] for name in paths)
    if (b095["b089_receipt_sha256"] != sha["b089"] or b097["b089_sha256"] != sha["b089"]
            or b099["inputs_sha256"]["fixture"] != sha["b097"] or fixture["b097_fixture_sha256"] != sha["b097"]
            or fixture["b099_sha256"] != sha["b099"] or raw["fixture_sha256"] != sha["b102_fixture"]):
        raise ValueError("return inputs do not bind to common archives")
    if fixture["torus_shifts"] != b097["torus_shifts"] or b097["coefficient_scale"] != 1 << 17:
        raise ValueError("wrong frozen torus codec")
    materials = budget(b089, b095, raw)
    bs_gs = bs_gs_costs(materials["retained_caps"])
    q = list(b089["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"])
    q14 = prod(q[:OUTPUT_LEVEL + 1])
    observed = observed_carries(raw, fixture, b099)
    return {
        "schema": "mollu/batch-103/paid-return-screen/v1",
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "inputs_sha256": sha,
        "source_lwe_dimension": SOURCE_N,
        "target_ckks_ring_degree": CKKS_N,
        "returned_real_rows": ROWS,
        "q14_phase_boundaries": {
            "q": str(q14),
            "torus_to_real_lane_gains": [(1 << (WORD_BITS - shift - 17)) if WORD_BITS - shift - 17 >= 0
                                        else str(Fraction(1, 1 << (shift + 17 - WORD_BITS)))
                                        for shift in b097["torus_shifts"]],
            "proportional_torus_decode_scale": str(Fraction(q14, 2)),
            "target_common_ckks_scale": str(1 << 34),
            "centred_lift_near_zero_phase_example": {
                "centered_phase": -2, "lift": str(M - 2), "carry": 1,
            },
        },
        "bank_budget": materials,
        "rectangular_bsgs_optimistic_late_fold": bs_gs,
        "transposed_fold_price": transposed_costs(materials["retained_caps"], materials["both_bridge_limits_bytes"]),
        "exact_slot_replay": exact_slot_packing(bs_gs["baby_width"]),
        "universal_scalar_decoder_witnesses": {str(r): strong_carry_witness(r) for r in (8, 16)},
        "binary_secret_support_at_most_weight16_log2_ceiling": sum(comb(SOURCE_N, h) for h in range(17)).bit_length(),
        "reduced_modulus_or_mask_options": smaller_return_options(q[1], 409, b094),
        "carry_tail_model_scale": str(M),
        "independent_uniform_mask_surrogate": [
            mask_tail_model(weight, radius)
            for weight in sorted({draw["source_key_weight"] for draw in raw["draws"]} | {409})
            for radius in (7, 15, 31)
        ],
        "actual_masked_carry_observations": observed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b102-fixture", type=Path, default=BENCHMARKS / "batch-102-categorical-cubic-fixture.json")
    parser.add_argument("--b102-raw", type=Path, default=BENCHMARKS / "batch-102-categorical-cubic-raw.json")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    canonical = json.dumps(receipt(args.b102_fixture, args.b102_raw), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if canonical != args.verify.read_text():
            raise ValueError("paid-return replay disagrees")
        print("Batch 103 paid-return exact screen verified")
    else:
        print(canonical, end="")


if __name__ == "__main__":
    main()
