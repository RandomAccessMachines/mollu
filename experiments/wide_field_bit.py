"""B191 rounded-sum collisions and native wide-field receipt replay."""

from fractions import Fraction
from hashlib import sha256
import json

from experiments.affine_torus_address import D, GRID, lift_term
from experiments.periodic_state_screen import B166, B178_REPLAY, QK_FIXTURE, ROOT, gap_data, nearest, read
from experiments.protected_quotient_screen import B184, residue_bounds


N = 1 << 14
FIELD = 70368744570881
Q_PRIME = 2013265921
LSB_PERIOD = 1 << 19
HALF = LSB_PERIOD // 2
OFFSET = HALF // 2
GRIDS = [1 << k for k in range(10, 20)]
NATIVE = "benchmarks/batch-191-wide-field-bit-raw.json"
SOURCE = "experiments/quantized/stories_b191_wide_field_bit_test.go"
B159 = "benchmarks/batch-159-aligned-phase-full-raw.json"
SOURCES = (B159, B166, B178_REPLAY, B184, QK_FIXTURE, "experiments/affine_torus_address.py",
           "experiments/wide_field_bit.py", NATIVE, SOURCE)


def word(coeff):
    return lift_term(coeff, 18, 273, True)


def switched(body, mask, grid):
    step = LSB_PERIOD // grid
    return nearest(Fraction(word(body) + OFFSET, step)) % grid, [
        nearest(Fraction(word(a), step)) % grid for a in mask
    ]


def phase_record(body, masks, grid):
    raw = [body + sum(mask) for mask in masks]
    exact = [(word(body) + OFFSET + sum(map(word, mask))) % LSB_PERIOD for mask in masks]
    cells = [switched(body, mask, grid) for mask in masks]
    sums = [(b + sum(a)) % grid for b, a in cells]
    return {"residues_q_prime": raw, "aligned_words": exact, "exact_low_bits": [w // HALF for w in exact],
            "summed_cells": sums, "same_component_tuples": all(cell == cells[0] for cell in cells)}


def check_residue_contract(gaps, head, pairs, phases):
    certs = [next(g for g in gaps if g.head == head and g.tokens == key) for key in pairs]
    bounds = [residue_bounds(Q_PRIME, g) for g in certs]
    assert all(lo <= value <= hi for value, (lo, hi) in zip(phases, bounds, strict=True))
    bands = [g.code_interval() for g in certs]
    return {"head": head, "pairs": pairs, "phase_bounds": bounds, "gain_f62_bands": bands,
            "band_separation_f62": max(bands[1][0] - bands[0][1], bands[0][0] - bands[1][1])}


def fixed_secret(gaps):
    # This family varies public masks while selecting the same positions.
    body = -47_416_320
    lead = [3_856, 3_824]
    follow = [34_809_632, 3_824]
    adjustment = follow[0] - (242 * GRID)
    assert adjustment % (2 * GRID * D) == 0
    patterns = [
        (512, 0, (), (), 0),
        (256, 1, (127, 129), (128, 128), 224),
        (128, 2, (63, 65), (64, 64), 224),
        (64, 4, (31, 33), (32, 32), 224),
        (32, 9, (15, 17), (16, 16), 192),
        (16, 17, (7, 9), (8, 8), 208),
        (8, 34, (3, 5), (4, 4), 208),
        (4, 68, (1, 3), (2, 2), 208),
        (2, 68, (3, 3), (1, 5), 72),
    ]
    outcomes = []
    for step, repeats, before, after, last in patterns:
        if repeats:
            a = [GRID * x for x in before] * repeats + [GRID * last]
            b = [GRID * x for x in after] * repeats + [GRID * (last + 1) + adjustment]
        else:
            a, b = lead, follow
        assert len(a) == len(b) <= 229
        assert max(map(abs, a + b)) < Q_PRIME // 2
        result = phase_record(body, [a, b], LSB_PERIOD // step)
        assert result["residues_q_prime"] == [body + sum(lead), body + sum(follow)]
        assert result["exact_low_bits"] == [1, 0] and len(set(result["summed_cells"])) == 1
        outcomes.append({"grid": LSB_PERIOD // step, "step": step, "repeats": repeats,
                         "before_pair_gamma": before, "after_pair_gamma": after, "last_gamma_before": last,
                         "selected_blocks": len(a), **result})
    contract = check_residue_contract(gaps, 1, [(259, 421), (163, 271)], outcomes[0]["residues_q_prime"])
    assert contract["band_separation_f62"] > 0
    return {"body_q_prime": body, "sparse_masks": [lead, follow], "last_mask_extra_q_prime": adjustment,
            "actual_lane_contract": contract, "coincident_summed_cell": outcomes}


def fixed_public(gaps):
    # The clear body and all masks are fixed. The two keys select
    # different legal one-of-three columns of these same blocks.
    terms = [383, 385] * 90 + [256, 241]
    assert sum(terms) == 69617
    a = [-x * GRID for x in terms] + [-3014 * GRID * D]
    b = [x * GRID for x in terms] + [-893 * GRID * D]
    assert len(a) == len(b) <= 229 and max(map(abs, a + b)) < Q_PRIME // 2
    assert max(map(abs, terms)) <= D // 2
    rows = []
    for grid in GRIDS[1:]:
        result = phase_record(0, [a, b], grid)
        assert result["aligned_words"] == [LSB_PERIOD - 1, 1] and result["exact_low_bits"] == [1, 0]
        assert result["summed_cells"] == ([0, 0] if grid != LSB_PERIOD else [LSB_PERIOD - 1, 1])
        rows.append({"grid": grid, **result})
    contract = check_residue_contract(gaps, 1, [(259, 421), (163, 271)], rows[0]["residues_q_prime"])
    assert contract["band_separation_f62"] > 0
    return {"body_q_prime": 0, "paired_gamma": [383, 385], "pair_repetitions": 90, "final_gamma": [256, 241],
            "signed_independent_block_choices": len(a), "last_quotient_choices": [-3014, -893],
            "actual_lane_contract": contract, "cell_results": rows}


def native_replay(gaps):
    raw = read(NATIVE)
    assert raw["schema"] == "mollu/batch-191/native-wide-field-bit/v1" and raw["n"] == N and raw["t"] == FIELD
    prior, profile = read(B159), read(B166)["phase_profile"]
    assert raw["q"] == [profile["q0"], prior["q1"]] and raw["p"] == [prior["p0"]]
    assert raw["source_sha256"] == sha256((ROOT / SOURCE).read_bytes()).hexdigest()
    bits = raw["short_bits"]
    assert bits == [1, 1, 1, 0] and len(raw["inputs"]) == 4
    expected = []
    for record in raw["inputs"]:
        item = next(g for g in gaps if g.tokens == tuple(record["tokens"]) and g.query * 8 + g.head == record["slot"])
        body, mask = record["body_q_prime"], record["mask_q_prime"]
        selected = [x for x, bit in zip(mask, bits, strict=True) if bit]
        row = phase_record(body, [selected], 2 * N)
        residue = row["residues_q_prime"][0]
        assert residue_bounds(Q_PRIME, item)[0] <= residue <= residue_bounds(Q_PRIME, item)[1]
        assert row["exact_low_bits"][0] == record["required_lsb"] == row["summed_cells"][0] // N
        switched_body, switched_masks = switched(body, mask, 2 * N)
        expected.append((record["slot"], switched_body, switched_masks, row["summed_cells"][0], record["required_lsb"]))

    incumbent = read(B178_REPLAY)["b168_complete_weighted_projection"]
    ingress = read(B184)["cost_screen"]["B178_protected_ingress_serialized_bytes"]
    values = []
    for entry in raw["draws"]:
        keys, level = entry["keys"], entry["level"]
        assert len(keys) == 18
        brk, trace = keys[:4], keys[4:]
        assert len({record["bytes"] for record in brk}) == 1
        bank = sum(k["bytes"] for k in keys)
        brk_per = brk[0]["bytes"]
        traces = sum(k["bytes"] for k in trace)
        assert brk_per >= 4 * N * 8 * (level + 1) * (level + 2)
        assert traces >= 14 * 2 * N * 8 * (level + 1) * (level + 2)
        certified = entry["packed_slots_mismatched"] == 0
        for sample, want in zip(entry["samples"], expected, strict=True):
            slot, body, masks, phase, code = want
            assert [sample[k] for k in ("slot", "switched_body", "switched_masks", "switched_phase")] == [
                slot, body, masks, phase]
            assert sample["external_products"] == sum(m != 0 for m in masks)
            certified &= sample["lookup_coefficients_mismatched"] == sample["traced_sign_slots_mismatched"] == 0
            if entry["gate"]:
                assert sample["packed_code"] == code
        assert certified == entry["gate"]
        full = 687 * brk_per + traces + ingress
        values.append({"draw": entry["draw"], "level": level, "tested_bank_bytes": bank,
                       "one_rgsw_bytes": brk_per, "trace_bank_bytes": traces,
                       "projected_full_bank_bytes_with_ingress_before_tail": full,
                       "projected_bank_exceeds_complete_incumbent": full > incumbent["serialized_keys"],
                       "lookup_coefficient_errors": [s["lookup_coefficients_mismatched"] for s in entry["samples"]],
                       "traced_sign_slot_errors": [s["traced_sign_slots_mismatched"] for s in entry["samples"]],
                       "packed_slot_errors": entry["packed_slots_mismatched"], "gate": entry["gate"]})
    assert [(row["draw"], row["level"]) for row in values] == [(1, 0), (1, 1), (2, 0), (2, 1)]
    assert all(row["gate"] for row in values if row["level"] == 1)
    return {"test_blocks": values, "incumbent": incumbent, "serialized_ingress_bytes": ingress,
            "coefficient_floor_at_exact_degree_262144_full_rgsw": 4 * 262144 * 8 * 687}


def run():
    fixture = read(QK_FIXTURE)
    gaps = gap_data([*fixture["pairs"], fixture["warmup"]], read(B166)["phase_profile"])
    largest = (FIELD - 1) & -(FIELD - 1)
    return {"schema": "mollu/batch-191/wide-field-bit-replay/v1", "same_secret": fixed_secret(gaps),
            "same_public_mask": fixed_public(gaps), "largest_fully_split_grid_in_value_field": largest,
            "native": native_replay(gaps),
            "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
