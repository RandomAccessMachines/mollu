"""Replay the dense native sparse CoeffsToSlots phase and carry gate."""

import argparse
import base64
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import is_digest, strict_json
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.replay_b264_paired_chunk import Q, P, SLOTS, wire
from experiments.replay_b271_paid_scale import K, N, Q2, chart_errors, requirements, residual_errors, validate_key
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-274-sparse-raised-phase-raw.json"
SOURCE = "4e138890b3497524967f195cccfb381465970d32"
GATE = F(1, 2000)


def center(word, modulus):
    return (word + modulus // 2) % modulus - modulus // 2


def phase_data(scout, chart):
    assert scout["passed"] is True and "first_failure" not in scout
    assert scout["producer_energy_sha256"] == chart["frame"]["sha256"]
    before = [v for (v,) in struct.iter_unpack("<q", base64.b64decode(chart["centered_coefficients_le"], validate=True))]
    q = Q[0]
    principals = [center(2 * v, q) for v in before[::256]]
    assert principals == scout["incoming_principal"] and max(map(abs, principals)) * 8 < q
    lifted = list(map(int, scout["ideal_lifted_supported_coefficients"]))
    wraps = []
    for v, principal in zip(lifted, principals, strict=True):
        wrap, rem = divmod(v - principal, q)
        assert rem == 0
        wraps.append(wrap)
    assert len(wraps) == 32 and wraps == scout["integer_wraps"]
    outside = sum(abs(w) > 16 for w in wraps)
    assert outside == scout["wraps_outside_b272"] and outside > 0

    trace = list(map(int, scout["native_traced_all_coefficients"]))
    assert len(trace) == N and max(map(abs, trace)) <= math.prod(Q + (Q2,)) // 2
    support = max(abs(x - y) for x, y in zip(trace[::256], lifted, strict=True))
    other = max(abs(x) for j, x in enumerate(trace) if j % 256)
    assert F(max(support, other), q) <= GATE
    assert support / q == scout["trace_supported_max_error_over_q0"]
    assert other / q == scout["trace_off_support_max_over_q0"]

    assert scout["cts_returned_log_slots"] == 4 and scout["cts_output_scale_hex"] == "0x1p+52"
    order = [256 * int(f"{i % 16:04b}"[::-1], 2) + 4096 * (i // 16) for i in range(32)]
    assert scout["cts_coefficient_indices"] == order
    raw = base64.b64decode(scout["cts_full_complex_words_le"], validate=True)
    assert len(raw) == 16 * SLOTS
    errors = [F(0), F(0)]
    for slot, (real, imag) in enumerate(struct.iter_unpack("<dd", raw)):
        assert math.isfinite(real) and math.isfinite(imag)
        j = order[slot % 32]
        for k, coeff in enumerate((trace[j], lifted[j // 256])):
            errors[k] = max(errors[k], (F(real) - F(coeff, q))**2 + F(imag)**2)
    assert max(errors) <= GATE**2
    values = list(map(math.sqrt, errors))
    for error, label in zip(values, ("cts_max_error_from_native_trace", "cts_max_error_from_ideal_projected_lift"), strict=True):
        assert abs(error - scout[label]) < 2e-14
    return {"trace_supported_over_q0": support/q, "trace_off_support_over_q0": other/q,
            "cts_vs_trace_and_ideal": values, "carry_range": [min(wraps), max(wraps)], "outside_b272": outside}


def replay(path):
    raw = path.read_bytes()
    observed = strict_json(raw)
    assert observed["schema"] == "mollu/b274/sparse-raised-phase/v1" and observed["q"] == list(Q) + [Q2] and observed["p"] == [P]
    assert observed["status"] == "complete" and observed["accepted"] is True
    assert observed["source_revision"] == SOURCE and is_digest(observed["binary_sha256"])
    spec = ROOT / "research/batches/274-sparse-raised-phase-spec.md"
    model = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
    fixture = fixture_bytes()
    assert sha256(spec.read_bytes()).hexdigest() == observed["spec_sha256"]
    assert sha256(model.read_bytes()).hexdigest() == observed["b170_sha256"]
    assert sha256(fixture).hexdigest() == observed["fixture_sha256"]
    words, residual, energy = exact_fixture(strict_json(fixture), strict_json(model.read_bytes()))
    assert observed["clear_f46_sha256"] == words
    assert abs(parse_hex(observed["native_cts_matrix_gain_hex"]) - F(2**52, Q[0])) < F(1, 2**54)
    assert observed["native_cts_matrix_diagonals"] == 16

    seen = set()
    producer = [validate_key(k, seen) for k in observed["producer_key_union"]]
    expected = {g: max(requirements("B")[0].get(g, 0), requirements("C")[0].get(g, 0))
                for g in requirements("B")[0].keys() | requirements("C")[0].keys()}
    assert len(producer) == len(expected) == 19 and {g: cap for g, cap, _, _ in producer} == expected
    mandatory = {pow(5, j, 2*N) for j in (1, 2, 3, 4, 8, 12, 16, 32, 64, 128, 256, 512, 1024, 2048)} | {2*N - 1}
    fresh = [validate_key(k, seen) for k in observed["new_raised_keys"]]
    assert {g for g, cap, _, _ in fresh if cap == 2} == mandatory - {g for g, cap, _, _ in producer if cap == 2}
    assert len(fresh) == 12
    assert sum(w for _, _, w, _ in producer) == 7736576 and sum(w for _, _, w, _ in fresh) == 9440256

    effective = F(2**51*K, Q2)
    result = {}
    for label, arm, scout in zip("BC", observed["producer_arms"], observed["phase_scout"], strict=True):
        assert arm["arm"] == label and arm["qualified"] is True and "first_failure" not in arm
        assert arm["q1_residual_retained_words"] == 4*N
        paired = label == "C"
        demands, diagonals = requirements(label)
        assert sorted(demands.items()) == [(x["galois_element"], x["minimum_q_level"]) for x in arm["key_demands"]]
        assert diagonals == arm["new_required_galois_elements"]
        inputs = [wire(f, f"request_{i}", Q+(Q2,), 2, 350, seen) for i, f in enumerate(arm["request"])]
        assert inputs == [393566]*5
        residual_errors(arm["residual"], residual, paired, seen)
        chart_errors(arm["chart"], [r[:32] for r in energy], paired, seen, effective)
        result[label] = phase_data(scout, arm["chart"])

    return {"raw_sha256": sha256(raw).hexdigest(), "source_revision": SOURCE, "phase": result,
            "native_cts_phase_decision": "qualified_for_this_draw", "b272_domain": "dense_carries_exceed_frozen_interval",
            "additional_raised_seeded_native_bytes": sum(w for _, _, w, _ in fresh),
            "additional_raised_expanded_coefficient_bytes": sum(w for _, _, _, w in fresh),
            "total_issued_seeded_native_bytes": sum(w for _, _, w, _ in producer + fresh)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, default=RAW, nargs="?")
    args = parser.parse_args()
    print(json.dumps(replay(args.raw), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
