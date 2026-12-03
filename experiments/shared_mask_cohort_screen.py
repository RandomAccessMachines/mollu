#!/usr/bin/env python3
"""Replay the B197 shared-mask phase, extension and material screen."""

import argparse
import hashlib
import json
import random
from fractions import Fraction
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
B168 = Path("benchmarks/batch-168-shared-weighted-comparison-raw.json")
B178 = Path("benchmarks/batch-178-module-sign-raw.json")
B192 = Path("benchmarks/batch-192-smooth-affine-gain.json")
B195 = Path("benchmarks/batch-195-block-dither.json")
RECEIPT = Path("benchmarks/batch-197-shared-mask-cohort.json")
SPEC = Path("research/batches/197-shared-mask-cohort-spec.md")
B178_EXTRACT = Path("experiments/quantized/stories_module_sign_return_test.go")
B178_LABELS = Path("experiments/quantized/stories_aligned_torus_test.go")
DEGREE, SHORT, SLOTS, CELLS = 1024, 687, 256, 32768
PBS_DEGREE, RANK, WORD_BYTES = 512, 3, 8
CHUNKS = CELLS // (2 * PBS_DEGREE)


def read(path):
    return json.loads((ROOT / path).read_bytes())


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def retained_positions():
    labels = [sum(3**j for j in range(7) if index & (1 << j)) for index in range(128)]
    labels = [position for position in labels if 16 * position + 14 < 16 * DEGREE]
    return [labels[: SLOTS - start] for start in range(0, SLOTS, len(labels))]


def product(mask, secret):
    """Multiply by sparse convolution and reduce Y**N to -1."""
    result = [0] * DEGREE
    for k, s in enumerate(secret):
        if s:
            for u, a in enumerate(mask):
                wrap, index = divmod(u + k, DEGREE)
                result[index] += (-1 if wrap else 1) * s * a
    return result


def common_words(mask, first, offsets):
    # A translated template uses the same column indices under every view.
    rows = range(-SHORT + 1, max(offsets) + 1)
    public = []
    for u in rows:
        wrap, index = divmod(first + u, DEGREE)
        public.append((-1 if wrap % 2 else 1) * mask[index])
    return public


def common_phase(mask, secret, first, offsets):
    public = common_words(mask, first, offsets)
    return [sum(public[j + SHORT - 1 - k] * s for k, s in enumerate(secret)) for j in offsets]


def phase_screen(cohort, position_lists):
    # Each synthetic block has either no bit or one uniformly picked position.
    rng = random.Random(197)
    choices = [rng.randrange(4) for _ in range(SHORT // 3)]
    secret = [int(j == choice) for choice in choices for j in range(3)]
    masks = [[rng.randrange(-2**34, 2**34) for _ in range(DEGREE)] for _ in position_lists]
    references = [product(mask, secret) for mask in masks]
    assert common_phase(masks[0], secret, 0, cohort) == [references[0][j] for j in cohort]

    single_mask = [1] + [0] * (DEGREE - 1)
    single_secret = [1] + [0] * (SHORT - 1)
    witness = common_phase(single_mask, single_secret, 0, cohort[:2])
    assert witness == [product(single_mask, single_secret)[j] for j in cohort[:2]] == [1, 0]

    templates = []
    for width in (1, 2, 4, 8, 16):
        offsets = position_lists[0][:width]
        heads = []
        for positions, mask, reference in zip(position_lists, masks, references, strict=True):
            assert len(positions) % width == 0
            starts = positions[::width]
            for i, first in enumerate(starts):
                translated = [first + j for j in offsets]
                assert translated == positions[i * width : (i + 1) * width]
                assert common_phase(mask, secret, first, offsets) == [reference[j] for j in translated]
            heads.append(len(starts))
        templates.append({"offsets": offsets, "groups_per_mask": heads, "cohorts": sum(heads),
                          "phase_comparisons": width * sum(heads)})
    wrapped_mask = [0] * DEGREE
    wrapped_mask[-4] = 1
    wrapped_secret = [0] * SHORT
    wrapped_secret[4] = 1
    assert product(wrapped_mask, wrapped_secret)[0] == common_phase(wrapped_mask, wrapped_secret, 0, [0])[0] == -1
    return {"synthetic_mask_and_key_seed": 197, "cohort_phase_comparisons": len(cohort),
            "three_mask_templates": templates, "first_two_positions": cohort[:2],
            "same_column_counterexample": witness, "wrapped_phase_witness": -1}


def rotate(poly, shift):
    output = [0] * len(poly)
    for i, value in enumerate(poly):
        wrap, index = divmod(i + shift, len(poly))
        output[index] = (-1 if wrap % 2 else 1) * value
    return output


def rotate_components(components, shift):
    output = [None] * len(components)
    for i, poly in enumerate(components):
        step, index = divmod(i + shift, len(components))
        output[index] = rotate(poly, step)
    return output


def extension_screen():
    chunks, short_degree = 4, 4
    words, bodies = [-19, 7, 20], [-9, 13, 5]
    lane_bits = ([1, 0, 1], [0, 1, 1], [1, 1, 0])
    output_coefficients = []
    for lane, bits in enumerate(lane_bits):
        # Arbitrary antiperiodic tables with distinct lane values.
        table = [2 * i + lane + 1 for i in range(chunks * short_degree)]
        accumulator = rotate(table, -bodies[lane])
        components = [accumulator[i::chunks] for i in range(chunks)]
        for word, bit in zip(words, bits, strict=True):
            rotated = rotate_components(components, -word)
            components = [
                [a + bit * (b - a) for a, b in zip(original, shifted, strict=True)]
                for original, shifted in zip(components, rotated, strict=True)
            ]
        flat = [components[i % chunks][i // chunks] for i in range(chunks * short_degree)]
        assert flat == rotate(table, -(bodies[lane] + sum(a * b for a, b in zip(words, bits, strict=True))))
        output_coefficients.append(flat[0])
    return {"toy_degree": chunks * short_degree, "toy_chunks": chunks,
            "toy_phase_comparisons": chunks * short_degree * len(lane_bits),
            "toy_coefficient_zero": output_coefficients}


def interleaved_return_screen():
    rng = random.Random(198)
    rank, lanes, degree, wider = 3, 2, 4, 32
    masks = [[rng.randrange(-10, 11) for _ in range(degree)] for _ in range(rank)]
    secrets = [[[rng.randrange(2) for _ in range(degree)] for _ in range(lanes)] for _ in range(rank)]
    bodies = [[rng.randrange(-10, 11) for _ in range(degree)] for _ in range(lanes)]

    def minus_phase(body, a_polys, s_polys):
        phase = body.copy()
        for a, s in zip(a_polys, s_polys, strict=True):
            for i, value in enumerate(a):
                for j, term in enumerate(rotate(s, i)):
                    phase[j] -= value * term
        return phase

    def mix(polys):
        return [p[i] for i in range(degree) for p in polys]

    def embed(poly):
        stride = wider // len(poly)
        return [poly[i // stride] if i % stride == 0 else 0 for i in range(wider)]

    lanes_expected = [minus_phase(bodies[j], masks, [s[j] for s in secrets]) for j in range(lanes)]
    zero = [0] * degree
    packed_masks = [mix([a, zero]) for a in masks]
    packed_secrets = [mix(s) for s in secrets]
    packed_body = mix(bodies)
    phase = minus_phase(packed_body, packed_masks, packed_secrets)
    assert phase == mix(lanes_expected)
    wide_phase = minus_phase(embed(packed_body), [embed(a) for a in packed_masks], [embed(s) for s in packed_secrets])
    assert wide_phase == embed(phase)
    # Interleaving does not zero the nonselected coefficients of an accumulator.
    shifted = rotate(phase, lanes)
    collision = phase[lanes] + shifted[lanes]
    assert collision != phase[0]
    return {"toy_seed": 198, "toy_rank": rank, "toy_wide_coefficients_checked": wider,
            "toy_half_ring_phase": lanes_expected, "toy_packed_phase": phase,
            "toy_shift_and_add_observed": collision, "toy_shift_and_add_expected": phase[0],
            "modeled_interleaved_degree": PBS_DEGREE * lanes, "modeled_wide_embedding_stride": 16384 // (PBS_DEGREE * lanes)}


def prices(n, width, rank, degree=PBS_DEGREE):
    table_grant = n * (rank + width) * degree * WORD_BYTES
    expanded = n * (rank + width)**2 * degree * WORD_BYTES
    active_rows = n * rank + width * SHORT
    return {"input_coordinates": n, "lanes": width, "rank": rank, "degree": degree,
            "table_7_favorable_seeded_bytes": table_grant,
            "ordinary_mask_seeded_body_bytes": table_grant * width,
            "ordinary_mask_seeded_skipping_known_zero_diagonal_rows_bytes": active_rows * width * degree * WORD_BYTES,
            "expanded_coefficient_bytes": expanded}


def work(n, width, calls):
    # Match the simple per-coordinate CMUX schedule in both models.
    cm_polys = calls * CHUNKS * n * (RANK + width)
    independent_polys = calls * CHUNKS * SHORT * width * (RANK + 1)
    return {"cm_extended_external_products": calls * CHUNKS * n,
            "independent_extended_external_products": calls * CHUNKS * SHORT * width,
            "cm_decomposed_polynomials": cm_polys, "independent_decomposed_polynomials": independent_polys,
            "cm_polynomial_products": cm_polys * (RANK + width),
            "independent_polynomial_products": independent_polys * (RANK + 1),
            "polynomial_product_ratio": str(Fraction(cm_polys * (RANK + width), independent_polys * (RANK + 1)))}


def budget(b168, b178, b192):
    incumbent = [next(a for a in draw if a["arm"] == "shared_weighted") for draw in b168["draws"]]
    baseline, = {a["key_bank"]["bytes"] for a in incumbent}
    old_keys = [{k["name"]: k["bytes"] for k in block["published_keys"]} for block in b178["blocks"]]
    assert all(k == old_keys[0] for k in old_keys)
    old = old_keys[0]["stock_uint2_brk"]
    assert old == 40 + prices(SHORT, 1, RANK)["expanded_coefficient_bytes"]
    late = b192["separate_late_residue_value_fold_price"]
    q4_model = late["one_modeled_seeded_Q4_switch_coeff_bytes"]
    assert q4_model == 16384 * 5 * 6 * WORD_BYTES
    residual_price = late["optimistic_subtotal_before_return_bytes"] - old
    return {"B168_serialized_key_bytes": baseline,
            "B168_packet_cpu_ns_median_diagnostic": int(median(a["packet"]["online_process_cpu_ns"] for a in incumbent)),
            "removed_B178_ordinary_BRK_bytes": old, "unchanged_non_BRK_subtotal_bytes": residual_price,
            "maximum_CM_coarse_plus_return_bytes": baseline - residual_price,
            "one_hypothetical_seeded_Q4_return_row_bytes": q4_model}


def replay():
    b195 = read(B195)
    positions = retained_positions()
    assert list(map(len, positions)) == [112, 112, 32]
    cohort = [p for p in positions[0] if p % 3 == 0 and p <= DEGREE - SHORT]
    selected = b195["shared_coefficient_dither"]["sufficient_shared_cohorts"][0][0]
    assert (len(cohort), cohort[0], cohort[-1]) == (selected["positions"], *selected["range"])
    guard, = [o for o in b195["screen"]["options"] if o["Taylor_order"] == 2 and o["full_turn_cells"] == CELLS]
    assert guard["passes_all_clear_gates"] and guard["occupied_antipodal_pairs"] == 0
    assert guard["modeled_pinned_extended_interior_calls"] == SLOTS * (SHORT - 6) * CHUNKS

    phase = phase_screen(cohort, positions)
    available = budget(read(B168), read(B178), read(B192))
    headroom = available["maximum_CM_coarse_plus_return_bytes"]
    return_row = available["one_hypothetical_seeded_Q4_return_row_bytes"]
    w, n = len(cohort), SHORT + max(cohort)
    extended = prices(n, w, RANK)
    optimistic = prices(SHORT, w, 0)
    assert optimistic["table_7_favorable_seeded_bytes"] > headroom
    variants = []
    for template in phase["three_mask_templates"]:
        offsets, calls = template["offsets"], template["cohorts"]
        width = len(offsets)
        inventory = prices(SHORT + max(offsets), width, RANK)
        remaining = headroom - inventory["ordinary_mask_seeded_body_bytes"]
        variants.append({**template, **inventory, "work": work(inventory["input_coordinates"], width, calls),
                         "ordinary_mask_seeded_headroom_before_return_bytes": remaining,
                         "separate_columns_return_row_stress_count": RANK * width,
                         "headroom_after_separate_columns_return_row_stress_bytes": remaining - RANK * width * return_row,
                         "interleaved_return_row_stress_count": RANK,
                         "headroom_after_interleaved_return_row_stress_bytes": remaining - RANK * return_row})
    return {"schema": "mollu/batch-197/shared-mask-cohort/v1", "cohort": cohort,
            "guard": guard, "rounding_tail": b195["tail"], "phase": phase, "extension": extension_screen(),
            "interleaved_return": interleaved_return_screen(),
            "three_mask_position_counts": list(map(len, positions)), "budget": available,
            "one_cohort": {"direct": prices(n, w, RANK, CELLS // 2), "extended": extended,
                           "unphysical_rank_zero_stress": optimistic, "work": work(n, w, 1),
                           "table_7_favorable_extended_over_replacement_budget_bytes":
                               extended["table_7_favorable_seeded_bytes"] - headroom},
            "conditional_three_mask_variants": variants,
            "conditional_three_mask_full_112_lane_inventory": prices(DEGREE, len(positions[0]), RANK),
            "source_sha256": {str(path): digest(path) for path in
                              (B168, B178, B192, B195, B178_EXTRACT, B178_LABELS, SPEC, Path(__file__).relative_to(ROOT))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="check the exact archived receipt")
    args = parser.parse_args()
    data = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if args.verify:
        if data != (ROOT / RECEIPT).read_text():
            raise SystemExit(f"Exact replay differs from {RECEIPT}")
        print(f"Exact replay matches {RECEIPT}")
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
