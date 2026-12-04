"""Replay B271's native residual, coefficient ingress, admission and union bytes."""

import argparse
import base64
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import is_digest, strict_json
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.replay_b264_paired_chunk import P, Q, SLOTS, wire
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-271-paid-scale-rms-raw.json"
SOURCE = "6b0e36006b3001bfe82ba3fe8fb30bd930263981"
N, Q2 = 8192, 1099511922689
K = Q2 // 1024
GATE = F(1, 2000)


def requirements(arm):
    def g(rotation):
        return pow(5, rotation, 2 * N)

    p = 32 if arm == "B" else 16
    keys = {g(p * j): 0 for j in (1, 2, 4, 16)}
    diagonals = {g(j) for j in (*range(1, 4), *range(4, p, 4))}
    keys.update({k: 1 for k in diagonals})
    keys.update({0: 2, 2 * N - 1: 2, g(2048): 2})
    if arm == "C":
        keys[g(1024)] = 2
    return keys, sorted(diagonals)


def validate_meta(meta, level, scale):
    assert (meta["n"], meta["slots"], meta["level"], meta["degree"], meta["log_rows"], meta["log_cols"],
            meta["is_batched"], meta["is_ntt"], meta["is_montgomery"]) == (N, SLOTS, level, 1, 0, 12, True, True, False)
    approx = parse_hex(meta["scale_hex"])
    assert abs(approx - scale) <= scale / 2**126
    return approx


def validate_key(obj, seen):
    g, cap = obj["galois_element"], obj["q_level"]
    rows = cap + 1
    moduli = (Q + (Q2,))[:rows] + (P,)
    assert obj["p_level"] == 0 and obj["rows"] == rows
    base = 16 + 8 * rows + (16 if g else 0)
    poly = 16 + 8 * len(moduli)
    overhead = base + 32 + rows * (8 + poly)
    name = f"rotate_{g}_q{cap}" if g else "relinearize_q2"
    size = wire(obj["seeded_wire"], name, moduli, rows, overhead, seen)
    unseeded = 2 * (size - overhead)
    assert unseeded == obj["expanded_coefficient_bytes"]
    assert obj["expanded_native_bytes"] == unseeded + base + rows * (8 + 2 * poly)
    return g, cap, size, unseeded


def residual_errors(state, refs, paired, seen):
    validate_meta(state["metadata"], 1, F(2**51))
    assert wire(state["frame"], "retained_q1_residual", Q, 2, 334, seen) == 262478
    row = state["decoded"]
    assert "failure" not in row and row["slots"] == SLOTS and row["level"] == 1 and row["log2_scale"] == 51
    data = base64.b64decode(row["slot_components_le"], validate=True)
    assert len(data) == 16 * SLOTS
    e = [F(0), F(0)]
    stride = 16 if paired else 32
    for slot, (x, y) in enumerate(struct.iter_unpack("<dd", data)):
        assert math.isfinite(x) and math.isfinite(y)
        j = 64 * (slot % stride) + slot // stride % 64
        for k, ref in enumerate(refs):
            imag = ref[j + 1024] if paired else 0
            e[k] = max(e[k], (F(x) - ref[j])**2 + (F(y) - imag)**2)
    assert max(e) <= GATE**2
    values = list(map(math.sqrt, e))
    for x, label in zip(values, ("max_complex_exact_prepared_error", "max_complex_model_error"), strict=True):
        assert abs(x - row[label]) < 2e-14
    return values


def chart_errors(chart, refs, paired, seen, effective):
    scale = validate_meta(chart["metadata"], 0, 7 * effective**2 * 2**19 / Q[1])
    assert wire(chart["frame"], "coefficient_energy", Q[:1], 2, 318, seen) == 131390
    data = base64.b64decode(chart["centered_coefficients_le"], validate=True)
    assert len(data) == 8 * N
    coeffs = [v for (v,) in struct.iter_unpack("<q", data)]
    assert all(abs(n) <= Q[0] // 2 for n in coeffs)
    active = [F(x) / scale for x in coeffs[::256]]
    assert len(active) == 32 and max(map(abs, active)) < 1
    plain = [abs(v) for j, v in enumerate(coeffs) if j % 256]
    off, magnitude = max(plain) / scale, sum(plain) / scale
    assert off <= GATE
    assert abs(float(off) - chart["maximum_off_support_error"]) < 1e-19
    assert abs(float(magnitude) - chart["off_support_l1"]) < 1e-15
    stride = 16 if paired else 32
    es = []
    for ref in refs:
        diff = [x - y for x, y in zip(active, ref, strict=True)]
        sq = max(diff[j]**2 + (diff[j+16]**2 if paired else 0) for j in range(stride))
        assert sq <= GATE**2
        es.append(math.sqrt(sq))
    assert all(abs(x - chart[k]) < 2e-14 for x, k in zip(es, ("maximum_prepared_error", "maximum_model_error"), strict=True))
    assert chart["strict_tag_input_scale_hex"] == "0x1p+51" and chart["strict_tag_output_scale_hex"] == "0x1p+52"
    assert chart["strict_tag_verified_ntt_words"] == 2 * N and "strict_tag_failure" not in chart
    q = Q[0]
    strict_peak = max(abs((2 * c + q // 2) % q - q // 2) for c in coeffs)
    assert strict_peak == chart["strict_tag_centered_phase_peak"] and 8 * strict_peak < q
    return {"coefficient_prepared_model_max": es, "strict_radius": strict_peak / q,
            "max_off_support": float(off), "off_support_l1": float(magnitude)}


def replay(path):
    assert Q2 % (2 * N) == 1 and Q2.bit_length() == 41 and Q2 - 1024 * K == 1
    assert all(Q2 % d for d in range(2, math.isqrt(Q2) + 1))  # Exact trial division.
    raw = path.read_bytes()
    observed = strict_json(raw)
    assert observed["schema"] == "mollu/b271/paid-scale-rms/v1"
    assert observed["q"] == list(Q) + [Q2] and observed["p"] == [P]
    assert observed["status"] == "complete" and observed["accepted"] is True
    assert observed["source_revision"] == SOURCE and is_digest(observed["binary_sha256"])
    spec = ROOT / "research/batches/271-paid-scale-rms-spec.md"
    model = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
    fixture = fixture_bytes()
    assert sha256(spec.read_bytes()).hexdigest() == observed["spec_sha256"]
    assert sha256(model.read_bytes()).hexdigest() == observed["b170_sha256"]
    assert sha256(fixture).hexdigest() == observed["fixture_sha256"]
    words, residual, energy = exact_fixture(strict_json(fixture), strict_json(model.read_bytes()))
    assert observed["clear_f46_sha256"] == words
    effective = F(2**51 * K, Q2)
    source = {arm: requirements(arm) for arm in "BC"}
    union = {g: max(source["B"][0].get(g, 0), source["C"][0].get(g, 0))
             for g in source["B"][0].keys() | source["C"][0].keys()}
    seen = set()
    result = []
    assert len(observed["blocks"]) == 2
    for draw, block in enumerate(observed["blocks"]):
        assert block["draw"] == draw and len(block["arms"]) == 2
        keys = [validate_key(item, seen) for item in block["key_union"]]
        assert dict((g, cap) for g, cap, _, _ in keys) == union and len(keys) == len(union) == 19
        assert Counter(cap for _, cap, _, _ in keys) == {0: 5, 1: 10, 2: 4}
        seeded = sum(size for _, _, size, _ in keys)
        expanded = sum(coeff for _, _, _, coeff in keys)
        assert (seeded, expanded) == (7736576, 15466496)
        one = {"draw": draw, "union_seeded_native_bytes": seeded, "union_expanded_coefficient_bytes": expanded, "arms": {}}
        for label, arm in zip("BC", block["arms"], strict=True):
            assert arm["arm"] == label and arm["qualified"] is True and "first_failure" not in arm
            assert (arm["q1_residual_retained_words"], arm["integer_scale_up_verified_ntt_words"]) == (4 * N, 6 * N)
            need, diagonals = source[label]
            assert [(w["galois_element"], w["minimum_q_level"]) for w in arm["key_demands"]] == sorted(need.items())
            assert arm["new_required_galois_elements"] == diagonals
            assert arm["matrix_coefficient_bytes"] == (32 if label == "B" else 16) * N * 3 * 8
            input_logs = [25, 25, 25, 25, 50] if label == "B" else [24, 25, 24, 25, 49]
            assert arm["input_scale_hex"] == [f"0x1p+{v}" for v in input_logs]
            req = [wire(f, f"request_{j}", Q + (Q2,), 2, 350, seen) for j, f in enumerate(arm["request"])]
            assert req == [393566] * 5
            scale = parse_hex(arm["energy_square_input_scale_hex"])
            assert abs(scale-effective) < effective / 2**126
            assert parse_hex(arm["energy_reduced_input_scale_hex"]) * (2 if label == "C" else 1) == scale
            # B stores natural real coordinates. C's two decoded residual components share a query index.
            err = residual_errors(arm["residual"], residual, label == "C", seen)
            details = chart_errors(arm["chart"], [r[:32] for r in energy], label == "C", seen, effective)
            packet = sum(req) + arm["residual"]["frame"]["native_bytes"] + arm["chart"]["frame"]["native_bytes"]
            actual_subset = sum(w for g, _, w, _ in keys if g in need)
            assert packet == 2361698 and actual_subset == {"B": 6818704, "C": 6294032}[label]
            one["arms"][label] = {**details, "residual_prepared_model_max": err, "native_packet_bytes": packet,
                                   "active_same_bank_serialized_bytes": actual_subset,
                                   "prepared_diagonal_coefficient_bytes": arm["matrix_coefficient_bytes"]}
        result.append(one)
    return {"source_revision": SOURCE, "raw_sha256": sha256(raw).hexdigest(), "draws": result,
            "decision": "both_layouts_passed_paid_coefficient_ingress_and_strict_scale_down",
            "bootstrap_keys_generated": 0, "includes_mod_up": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, default=RAW, nargs="?")
    args = parser.parse_args()
    print(json.dumps(replay(args.raw), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
