"""Check the B279 archived phases and cost, independently of the Go fold."""
import argparse
import base64
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.replay_b264_paired_chunk import wire
from experiments.replay_b271_paid_scale import N, Q2, requirements, validate_meta
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-279-reduced-energy-raw.json"
SOURCE = "9f617e461afd23f065bb425336d4c8c71c98118d"
Q = (16580609, 9007199253921793, Q2)
P = 9007199252840449
K = 23034


def phase(field):
    data = base64.b64decode(field, validate=True)
    assert len(data) == 4*N
    words = [c for (c,) in struct.iter_unpack("<i", data)]
    assert all(abs(c) <= Q[0]//2 for c in words)
    return words


def center(value):
    q = Q[0]
    return (value+q//2) % q-q//2


def direct_fold(words, stride):
    coefficients = [0]*N
    for rotation in range(64):
        galois = pow(5, stride*rotation, 2*N)
        for i, coefficient in enumerate(words):
            j = (i*galois) % (2*N)
            if j >= N:
                coefficients[j-N] -= coefficient
            else:
                coefficients[j] += coefficient
    return list(map(center, coefficients))


def lane_error(words, scale, ref, paired):
    values = [F(word)/scale for word in words[::256]]
    diff = [a-b for a, b in zip(values, ref, strict=True)]
    if paired:
        return math.sqrt(max(diff[j]**2+diff[j+16]**2 for j in range(16)))
    return float(max(map(abs, diff)))


def scope_errors(coefficients, scale, target, paired):
    return {"maximum_prepared_error": lane_error(coefficients, scale, target[0], paired),
            "maximum_model_error": lane_error(coefficients, scale, target[1], paired),
            "maximum_off_support_error": float(max(abs(c) for j, c in enumerate(coefficients)
                                                   if j % 256)/scale)}


def validate_keys(objects, seen):
    demand = {g: max(cap, requirements("C")[0].get(g, 0))
              for g, cap in requirements("B")[0].items()}
    for g, cap in requirements("C")[0].items():
        demand.setdefault(g, cap)
    assert {o["galois_element"]: o["q_level"] for o in objects} == demand
    assert len(objects) == len(demand) and Counter(demand.values()) == {0: 5, 1: 10, 2: 4}
    seeded = expanded = 0
    for obj in objects:
        g, cap = obj["galois_element"], obj["q_level"]
        rows = cap+1
        moduli = Q[:rows]+(P,)
        name = f"rotate_{g}_q{cap}" if g else "relinearize_q2"
        assert obj["p_level"] == 0 and obj["rows"] == rows
        header = 16+8*rows+(16 if g else 0)
        polynomial_header = 16+8*len(moduli)
        overhead = header+32+rows*(8+polynomial_header)
        frame = wire(obj["seeded_wire"], name, moduli, rows, overhead, seen)
        size = 2*(frame-overhead)
        assert size == obj["expanded_coefficient_bytes"]
        assert obj["expanded_native_bytes"] == size+header+rows*(8+2*polynomial_header)
        seeded += frame
        expanded += size
    return seeded, expanded


def replay(path):
    serialized = path.read_bytes()
    observed = strict_json(serialized)
    assert observed["schema"] == "mollu/b279/reduced-energy/v1" and observed["source_revision"] == SOURCE
    assert observed["status"] == "complete" and observed["accepted"] is False
    assert observed["q"] == list(Q) and observed["p"] == [P]
    assert observed["paid_integer"] == K and observed["strict_input_scale"] == 2**20
    assert all(q % (2*N) == 1 and prime64(q) for q in Q+(P,))
    spec = ROOT/"research/batches/279-reduced-energy-spec.md"
    norm = (ROOT/"benchmarks/batch-170-residual-rms-fixture.json").read_bytes()
    fixture = fixture_bytes()
    for label, data in (("spec", spec.read_bytes()), ("b170", norm), ("fixture", fixture)):
        assert sha256(data).hexdigest() == observed[f"{label}_sha256"]
    digest, residual, energy = exact_fixture(strict_json(fixture), strict_json(norm))
    assert digest == observed["clear_f46_sha256"]
    d = F(2**51*K, Q2)
    scale = 7*d**2*2**19/Q[1]
    expect = [r[:32] for r in energy]
    block, = observed["blocks"]
    assert block["draw"] == 0
    seen = set()
    seeded, expanded = validate_keys(block["key_union"], seen)
    assert (seeded, expanded) == (7736576, 15466496)
    result = {}
    for label, arm in zip("BC", block["arms"], strict=True):
        assert label == arm["arm"] and arm["first_failure"] == "coefficient_chart" and not arm["qualified"]
        assert arm["q1_residual_retained_words"] == 4*N and arm["integer_scale_up_verified_ntt_words"] == 6*N
        reduced = parse_hex(arm["energy_reduced_input_scale_hex"])
        assert abs(reduced*(2 if label == "C" else 1)-d) < d/2**126
        assert parse_hex(arm["energy_square_input_scale_hex"]) == reduced*(2 if label == "C" else 1)
        need, diagonals = requirements(label)
        assert [(w["galois_element"], w["minimum_q_level"]) for w in arm["key_demands"]] == sorted(need.items())
        assert arm["new_required_galois_elements"] == diagonals
        stride = 16 if label == "C" else 32
        requests = [wire(f, f"request_{i}", Q, 2, 350, seen) for i, f in enumerate(arm["request"])]
        assert requests == [393566]*5
        state = arm["residual"]
        validate_meta(state["metadata"], 1, F(2**51))
        residual_frame = wire(state["frame"], "retained_q1_residual", Q[:2], 2, 334, seen)
        row = state["decoded"]
        assert "failure" not in row and row["slots"] == N//2 and row["level"] == 1 and row["log2_scale"] == 51
        words = base64.b64decode(row["slot_components_le"], validate=True)
        assert len(words) == 8*N
        residual_error = [F(0), F(0)]
        for i, (x, y) in enumerate(struct.iter_unpack("<dd", words)):
            assert math.isfinite(x) and math.isfinite(y)
            j = 64*(i % stride)+(i//stride) % 64
            for k, ref in enumerate(residual):
                imag = ref[j+1024] if label == "C" else 0
                residual_error[k] = max(residual_error[k], (F(x)-ref[j])**2+(F(y)-imag)**2)
        residual_error = list(map(math.sqrt, residual_error))
        assert max(residual_error) <= 5e-4
        for error, name in zip(residual_error, ("max_complex_exact_prepared_error", "max_complex_model_error"), strict=True):
            assert abs(error-row[name]) < 2e-14
        chart = arm["reduced_modulus_energy"]
        measured = validate_meta(chart["metadata"], 0, scale)
        assert abs(parse_hex(chart["pre_fold_scale_hex"])*7-scale) < scale/2**126
        energy_frame = wire(chart["frame"], "coefficient_energy", Q[:1], 2, 318, seen)
        prefold = phase(chart["pre_fold_centered_i32_le"])
        after = phase(chart["centered_coefficients_le"])
        ideal = direct_fold(prefold, stride)
        delta = [center(a-b) for a, b in zip(after, ideal, strict=True)]
        assert max(map(abs, delta)) == chart["fold_vs_ideal_add_automorphism_peak_words"]
        assert sum(map(abs, delta)) == chart["fold_vs_ideal_add_automorphism_l1_words"]
        strict_peak = max(abs(center(v*2)) for v in after)
        assert 8*strict_peak < Q[0] and chart["strict_tag_centered_phase_peak"] == strict_peak
        assert chart["strict_tag_input_scale_hex"] == "0x1p+20" and chart["strict_tag_output_scale_hex"] == "0x1p+21"
        assert chart["strict_tag_verified_ntt_words"] == 2*N and "strict_tag_failure" not in chart
        actual_error = scope_errors(after, measured, expect, label == "C")
        assert min(actual_error.values()) > 5e-4
        assert all(abs(chart[k]-v) < 2e-14 for k, v in actual_error.items())
        result[label] = {"native_output_errors": actual_error, "residual_prepared_model_max": residual_error,
                         "ideal_fold_errors_from_actual_prefold": scope_errors(ideal, measured, expect, label == "C"),
                         "fold_local_supported_peak_words": max(map(abs, delta[::256])),
                         "fold_local_peak_words": max(map(abs, delta)), "strict_principal_radius": strict_peak/Q[0],
                         "native_packet_bytes": sum(requests)+residual_frame+energy_frame,
                         "coefficient_modeled_bitpacked_packet_with_native_headers_bytes":
                             sum(w["tight_with_native_headers_bytes"] for w in arm["request"])
                             +state["frame"]["tight_with_native_headers_bytes"]
                             +chart["frame"]["tight_with_native_headers_bytes"]}
    return {"source_revision": SOURCE, "raw_sha256": sha256(serialized).hexdigest(),
            "native_seeded_key_union_bytes": seeded, "expanded_key_union_coefficient_bytes": expanded,
            "decision": "both_charts_fail_despite_passing_residual_and_strict_entry_gates", "arms": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, nargs="?", default=RAW)
    args = parser.parse_args()
    print(json.dumps(replay(args.raw), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
