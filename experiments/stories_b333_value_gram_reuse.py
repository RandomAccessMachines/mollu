"""Exact value-cache reuse, residual energy and break-even checks."""

import argparse
from collections import Counter
from itertools import product
import json

from experiments import stories_b266_bgv_row_pair as b266
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.replay_b323_rms_scalar import PREPARED_SHA, inputs
from experiments.stories_b326_cross_energy_phase import digest


ROOT = b266.ROOT
SPEC = ROOT / "research/batches/333-value-gram-reuse-spec.md"
RESULT = ROOT / "benchmarks/batch-333-value-gram-reuse.json"
B265 = ROOT / "research/batches/265-paired-transport.md"


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def gram(columns):
    return tuple(tuple(dot(a, b) for b in columns) for a in columns)


def projection(columns, gains):
    return tuple(dot(row, gains) for row in zip(*columns, strict=True))


def signed_columns(columns, signs):
    return tuple(tuple(sign * x for x in col) for sign, col in zip(signs, columns, strict=True))


def signed_gram(matrix, signs):
    return tuple(tuple(x * signs[i] * signs[j] for j, x in enumerate(row)) for i, row in enumerate(matrix))


def gram_energy(columns, matrix, gains, a):
    r = tuple(x + y for x, y in zip(projection(columns, gains), a, strict=True))
    quadratic = dot(gains, (dot(row, gains) for row in matrix))
    direct = dot(r, r)
    from_affine = quadratic + 2 * dot(gains, (dot(col, a) for col in columns)) + dot(a, a)
    from_residual = quadratic + dot(a, (2*x - y for x, y in zip(r, a, strict=True)))
    require(direct == from_affine == from_residual, "Gram identity loses an affine component")
    return r, direct


def fixture_receipt():
    original, _ = inputs()
    rows = b266.fixture()
    matrices, grams, normalized_grams, signs_only = [], [], [], []
    affine, skips, records = [], [], []
    sign_roster = [(1, *tail) for tail in product((-1, 1), repeat=7)]
    for i, ((tokens, g, ds, a, ref, er), row) in enumerate(zip(rows, original, strict=True)):
        cols = tuple(zip(*ds, strict=True))
        matrix = gram(cols)
        require(tokens == row["tokens"] and all(x == m + (s << 17) for x, m, s in
                zip(a, row["mean"], row["skip_f13"], strict=True)), "changed affine skip")
        r, energy = gram_energy(cols, matrix, g, tuple(x << 16 for x in a))
        require(all(x << (b266.BITS - 46) == y[0] for x, y in zip(r, ref, strict=True)), "changed F46 residual")
        require(energy * (b266.ENERGY_DENOM >> 92) + 2 * b266.RESIDUAL_DENOM == er[0],
                "changed F92 energy before epsilon")
        matrices.append(cols)
        grams.append(matrix)
        normalized_grams.append(min(signed_gram(matrix, signs) for signs in sign_roster))
        signs_only.append(tuple(min(col, tuple(-x for x in col)) for col in cols))
        affine.append(tuple(a))
        skips.append(tuple(row["skip_f13"]))
        records.append({"row": i, "tokens": tokens, "difference_sha256": digest(cols), "gram_sha256": digest(matrix),
                        "gram_diagonal_f26": [matrix[j][j] for j in range(8)], "prepared_energy_f92": energy,
                        "skip_sha256": digest(skips[-1]), "affine_sha256": digest(affine[-1])})
    populations = Counter(signs_only)
    gram_populations = Counter(normalized_grams)
    return {"rows": records, "shape": [64, 8], "matrix_classes": len(set(matrices)),
            "matrix_classes_under_head_signs": len(populations), "largest_sign_compatible_matrix_class": max(populations.values()),
            "gram_classes": len(set(grams)), "gram_classes_under_head_signs": len(gram_populations),
            "largest_sign_compatible_gram_class": max(gram_populations.values()),
            "distinct_gram_diagonals": len({tuple(r["gram_diagonal_f26"]) for r in records}),
            "per_head_signed_column_classes": [len({row[h] for row in signs_only}) for h in range(8)],
            "distinct_value_token_pairs_ignoring_order": len({tuple(sorted(row[0])) for row in rows}),
            "distinct_skips": len(set(skips)), "distinct_affine_offsets": len(set(affine))}


def finite_cache():
    columns = ((2, -1, 0), (1, 0, -2))
    offset, new_column = (1, -1, 2), (0, 2, 1)
    scores = (-1, 0, 1)
    matrix = gram(columns)
    right = tuple(dot(a, new_column) for a in columns)
    enlarged = columns + (new_column,)
    updated = tuple(row + (x,) for row, x in zip(matrix, right, strict=True)) + (right + (dot(new_column, new_column),),)
    require(updated == gram(enlarged), "incremental Gram append differs from regeneration")
    for signs in product((-1, 1), repeat=3):
        require(signed_gram(updated, signs) == gram(signed_columns(enlarged, signs)), "signed append differs")
    witness = None
    checks = 0
    for gain, skip in product(product(scores, repeat=2), product(scores, repeat=3)):
        a = tuple(x + y for x, y in zip(offset, skip, strict=True))
        r, energy = gram_energy(columns, matrix, gain, a)
        for signs in product((-1, 1), repeat=2):
            signed = signed_columns(columns, signs)
            moved = tuple(x * sign for x, sign in zip(gain, signs, strict=True))
            require(signed_gram(matrix, signs) == gram(signed) and
                    gram_energy(signed, signed_gram(matrix, signs), moved, a) == (r, energy), "wrong cache sign transport")
        for new_gain in scores:
            gram_energy(enlarged, updated, (*gain, new_gain), a)
        without_skip = gram_energy(columns, matrix, gain, offset)[1]
        if witness is None and energy != without_skip:
            witness = {"gain": gain, "skip": skip, "correct_energy": energy, "energy_without_skip": without_skip}
        checks += 1
    require(witness is not None, "missing concrete skip witness")
    return {"cached_columns": columns, "affine_offset": offset, "gram": matrix, "appended_column": new_column,
            "updated_gram": updated, "queries_checked": checks, "signed_reuse_checks": 4 * checks,
            "append_query_checks": 3 * checks, "signed_append_checks": 8, "omitting_skip_witness": witness}


def lane_cost(d, h):
    entries = h * (h + 1) // 2
    setup = d * entries

    def compare(online, *grants):
        saved = d - online
        return {"online_product_lanes": online, "grants": grants,
                "strict_first_profitable_query_count": setup // saved + 1 if saved > 0 else None}

    return {"incumbent_per_query_product_lanes": d, "half_gram_entries": entries, "cold_setup_product_lanes": setup,
            "contracted_private_skip": compare(d + 2 * entries),
            "skip_granted": compare(2 * entries, "affine skip energy contribution free"),
            "skip_and_query_monomials_granted": compare(entries, "affine skip energy contribution free", "gain monomials free"),
            "append_product_lanes": {str(k): d * (h * k + k * (k + 1) // 2) for k in (1, 8)}}


def packed_cost(d, h):
    incumbent = strict_json(b266.B263.read_bytes())
    profile = next(p for p in incumbent["profiles"] if p["name"] == "small_p_singleton")
    require(incumbent["passed_all_profiles"] and incumbent["ring_degree"] == 4096 and incumbent["slots"] == 2048
            and profile["digit_bits"] == 0 and len(profile["p"]) == 1, "changed B263 cost control")
    n, slots = incumbent["ring_degree"], incumbent["slots"]
    qbits = [x.bit_length() for x in incumbent["q"]] + [53]
    pb = profile["p"][0].bit_length()
    keys = incumbent["draws"]["small_p_singleton"][0]["evaluation_keys"]
    needed = {0: ("square", 1), **{pow(5, s, 2*n): (f"feature fold shift {s}", 0) for s in (32, 64, 128, 512)}}
    required = [k for k in keys if k["galois_element"] in needed]
    require({k["galois_element"]: k["q_level"] for k in required} == {i: v[1] for i, v in needed.items()},
            "B263 square subgraph differs from archived key caps")

    def tight_key(level):
        return n * (level + 1) * (sum(qbits[:level + 1]) + pb) // 8

    baseline_bytes = sum(tight_key(level) for _, level in needed.values())
    require(baseline_bytes == sum(k["seeded_wire"]["tight_coefficient_bytes"] for k in required),
            "seeded key model disagrees with incumbent coefficient receipt")
    carried = {i: {"incumbent": level, "cache_or_query_monomial_stage": level + 1, "maximum": level + 1,
                   "tight_seeded_coefficient_bytes": tight_key(level + 1)} for i, (_, level) in needed.items()}
    batch = 32
    terms = h * (h + 1) // 2 * batch
    final_frames = (batch * d + terms + slots - 1) // slots
    return {"queries": batch, "degree": n, "slots": slots, "packed_baseline_products": 1,
            "packed_gram_online_products_granting_one_shared_final_frame": 2,
            "packed_gram_online_products_with_incumbent_slot_capacity": 1 + final_frames,
            "final_product_frames_for_vector_cross_and_gram_terms_at_incumbent_degree": final_frames,
            "private_skip_slots": batch * d, "gram_term_slots": terms,
            "baseline_max_q_level": 1, "gram_max_q_level_for_two_ordinary_rescales": 2,
            "gram_residency_at_q1_tight_coefficient_bytes_for_one_frame": 2 * n * sum(qbits[:2]) // 8,
            "price_only_q_widths": qbits, "p_width": pb, "max_prefix_benchmark_key_union": carried,
            "incumbent_square_subgraph_tight_seeded_key_coefficient_bytes": baseline_bytes,
            "gram_favorable_tight_seeded_key_coefficient_bytes": sum(x["tight_seeded_coefficient_bytes"] for x in carried.values())}


def replay():
    return {"schema": "mollu/batch-333/value-gram-reuse/v1", "spec_sha256": file_sha256(SPEC),
            "source_hashes": {"B219": PREPARED_SHA, "B170": file_sha256(b266.B170), "B263": file_sha256(b266.B263),
                              "B265_report": file_sha256(B265)},
            "prepared_fixture": fixture_receipt(), "finite_fixed_cache": finite_cache(),
            "scalar_product_lane_model": lane_cost(64, 8), "optimistic_ckks_packing_model": packed_cost(64, 8),
            "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    text = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(text == RESULT.read_text(), "B333 exact replay differs")
        print(f"Verified {RESULT.relative_to(ROOT)}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
