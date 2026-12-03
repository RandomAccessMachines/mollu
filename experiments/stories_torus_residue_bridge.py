"""Replay the keyed proportional torus return with integer phase checks."""

import argparse
import json
from fractions import Fraction
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import (
    B099, B102, FEATURE_GATE, GAP_SCALE, ROOT, TORUS, archived, confirm_fixture, digest, emit,
    evaluate_at, folded_words,
)


B108 = B102.parent / "batch-108-torus-residue-bridge"
FIELDS = (786433, 5767169)
Q = 70368744210433
P = 4398046150657
SOURCES = (
    "stories_torus_residue_bridge_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
    "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
)


def centered(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def ratio(value):
    return [value.numerator, value.denominator]


def decode_constant(phase, field, scale_inverse):
    return ((field*phase + Q//2)//Q) * scale_inverse % field


def check_record(draw, fixture, caps):
    fold = folded_words(fixture)
    ntt_degree = 8192
    rotations = [pow(5, 1 << j, 2 * ntt_degree) for j in range(12)] + [2 * ntt_degree - 1]
    keys = draw["bridge_keys"]
    if [k["name"] for k in keys] != ["ring-switch"] + ["trace"] * len(rotations) or (
            [k.get("galois_element") for k in keys] != [None] + rotations or
            [k["serialized_bytes"] for k in keys] != [262240] + [262256] * len(rotations)):
        raise ValueError("invalid evaluation key inventory")
    if (draw["blind_rotation_key"]["name"] != "blind-rotation"
            or draw["blind_rotation_key"]["serialized_bytes"] != 4*630*2048*3*8+40
            or not 0 <= draw["source_key_weight"] <= 1733):
        raise ValueError("incorrect raised source geometry")
    field_stats = [{"constant_phase_misses": [0]*3, "first_slot_misses": [0]*3,
                    "nonconstant_slot_vectors": [0]*3, "complete_slot_misses": [0]*3,
                    "max_phase_residual_inputs": [Fraction(0)]*3,
                    "first_failed_double": None, "first_failed_output": None} for _ in FIELDS]
    address_max, feature_max = 0, Fraction(0)
    address_misses = []
    coefficient_errors = [0] * 4
    residue_contribution_max = [Fraction(0)] * 2
    timings, allocs, wall, lane_values = [], [], [], {}
    for p, r in zip(fixture["probes"], draw["probes"], strict=True):
        address = r["address"]
        if r["label"] != p["label"] or not -1024 <= address < 1024 or not (
                r["transport_process_cpu_ns"] > 0 and r["transport_wall_ns"] > 0 and
                r["transport_allocated_bytes"] >= 0):
            raise ValueError("incorrect probe order, phase or timing metadata")
        displacement = address - (p["gap_word"] >> 35)
        address_max = max(address_max, abs(displacement))
        if abs(displacement) > 10:
            address_misses.append({"label": p["label"], "displacement": displacement})
        timings.append(r["transport_process_cpu_ns"])
        wall.append(r["transport_wall_ns"])
        allocs.append(r["transport_allocated_bytes"])
        q, cell = divmod(address // 8, 128)
        table_words = [(-1 if q % 2 else 1) * w for w in fold[cell]]
        v = []
        for k, (lane, w, shift) in enumerate(zip(r["lanes"], table_words, fixture["torus_shifts"], strict=True)):
            y, switched, isolated = lane["torus_phase"], lane["transported_phase"], lane["isolated_phase"]
            if w != lane["word"] or not -TORUS//2 <= y < TORUS//2 or not (0 <= switched < Q and 0 <= isolated < Q):
                raise ValueError("noncanonical phase or changed table word")
            t = TORUS >> shift
            coefficient_errors[k] = max(coefficient_errors[k], abs(y - (w << shift)))
            v.append(Fraction(y, fixture["coefficient_scale"] << shift))
            ring_error = Fraction(centered(switched*TORUS - Q*y, Q*TORUS), TORUS)
            trace_error = centered(isolated-switched, Q)
            residue_contribution_max[0] = max(residue_contribution_max[0], abs(ring_error))
            residue_contribution_max[1] = max(residue_contribution_max[1], abs(trace_error))
            for p_field, run, stats in zip(FIELDS, lane["fields"], field_stats, strict=True):
                lam, remainder = divmod(p_field-1, t)
                if remainder or not lam:
                    raise ValueError("plaintext step is not compatible")
                start = Fraction(p_field*y, TORUS) - lam*w
                phase_steps = (start, start + p_field*ring_error/Q, start + p_field*(ring_error+trace_error)/Q)
                for j, residual in enumerate(phase_steps):
                    stats["constant_phase_misses"][j] += abs(residual) >= Fraction(1, 2)
                    stats["max_phase_residual_inputs"][j] = max(stats["max_phase_residual_inputs"][j], abs(residual))
                # Multiplying by two with unchanged metadata doubles the raw phase.
                if run["double_phase"] != 2*isolated % Q:
                    raise ValueError("unexpected phase through native scalar multiplication")
                scale_inverse = pow(lam, -1, p_field)
                expected_value = decode_constant(isolated, p_field, scale_inverse)
                expected_double = decode_constant(run["double_phase"], p_field, scale_inverse)
                for j, (got, want, model, slot_misses) in enumerate(zip(
                        (run["value"], run["add_one"], run["double"]), (w, w+1, 2*w),
                        (expected_value, None, expected_double), run["slot_mismatches_value_add_double"], strict=True)):
                    if not (0 <= got < p_field and 0 <= slot_misses < ntt_degree):
                        raise ValueError("decoded data outside its declared ring or shape")
                    if not slot_misses and model is not None and got != model:
                        raise ValueError("constant decoded slots disagree with exact coefficient rounding")
                    fail = bool(slot_misses or got != want % p_field)
                    stats["first_slot_misses"][j] += got != want % p_field
                    stats["nonconstant_slot_vectors"][j] += bool(slot_misses)
                    stats["complete_slot_misses"][j] += fail
                    key = {0: "first_failed_output", 2: "first_failed_double"}.get(j)
                    if fail and key and stats[key] is None:
                        stats[key] = {"label": r["label"], "lane": k, "expected": want % p_field,
                                      "first_slot": got, "disagreeing_slots": slot_misses,
                                      "direct_residual": ratio(phase_steps[-1] * (2 if j == 2 else 1))}
        lane_values[r["label"]] = evaluate_at(v, Fraction(p["gap_word"], GAP_SCALE))
    for pair in fixture["model_pairs"]:
        errors = [lane_values[k]-Fraction(x) for k, x in zip(pair["probes"], pair["target"], strict=True)]
        feature_max = max(feature_max, *(abs(sum(Fraction(w)*err for w, err in zip(column, errors, strict=True)))
                                         for column in zip(*pair["head_weights"], strict=True)))
    for stats in field_stats:
        stats["max_phase_residual_inputs"] = list(map(ratio, stats["max_phase_residual_inputs"]))
    return {"source_gate": (address_max <= 10 and all(e <= c for e, c in zip(coefficient_errors, caps, strict=True))
                            and feature_max <= FEATURE_GATE),
            "max_address_displacement": address_max, "source_max_lane_errors": coefficient_errors,
            "source_address_misses": address_misses,
            "source_max_feature_error": float(feature_max),
            "raw_column_to_ring_error_max_Q_units": ratio(residue_contribution_max[0]),
            "trace_error_max_Q_units": ratio(residue_contribution_max[1]),
            "field_counts_and_witnesses": dict(zip(map(str, FIELDS), field_stats, strict=True)),
            "bridge_key_coefficient_bytes": len(keys) * 2 * 2 * ntt_degree * 8,
            "bridge_key_serialized_bytes": sum(x["serialized_bytes"] for x in keys),
            "median_transport_cpu_ns": median(timings), "median_transport_wall_ns": median(wall),
            "median_transport_allocated_bytes": median(allocs)}


def replay(fixture_path, raw_path, binary=None):
    fixture = json.loads(fixture_path.read_bytes())
    confirm_fixture(fixture)
    raw = json.loads(raw_path.read_bytes())
    expected = {
        "schema": "mollu/batch-108/residue-bridge/v1", "fixture_sha256": digest(fixture_path),
        "sources_sha256": {name: digest(ROOT / "experiments/quantized" / name) for name in SOURCES},
        "gomaxprocs": 2, "gogc": "100", "gomemlimit": "2000MiB", "source_degree": 2048,
        "target_degree": 8192, "source_profile": "b106/d3", "target_Q": [Q], "target_P": [P],
        "plaintext_primes": list(FIELDS), "target_secret_law": {"Type": "Ternary", "P": 2/3},
        "target_error_law": {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2},
    }
    if any(raw[k] != v for k, v in expected.items()) or (binary is not None and raw["binary_sha256"] != digest(binary)):
        raise ValueError("changed executable, sources or parameters")
    if [draw["draw"] for draw in raw["draws"]] != [0, 1]:
        raise ValueError("incomplete experiment")
    keys, input_hashes, reports = set(), set(), []
    caps = json.loads(B099.read_bytes())["lane_caps_torus_words"]["future_1024-2"]
    for draw in raw["draws"]:
        newly = {k["sha256"] for k in draw["bridge_keys"] + [draw["blind_rotation_key"]]}
        inputs = {p["input_sha256"] for p in draw["probes"]}
        if (len(newly) != 15 or newly & keys or len(inputs) != 94 or inputs & input_hashes
                or any(len(x) != 64 or any(c not in "0123456789abcdef" for c in x) for x in newly | inputs)):
            raise ValueError("duplicate, missing or malformed evidence hashes")
        keys.update(newly)
        input_hashes.update(inputs)
        reports.append(check_record(draw, fixture, caps))
    primary = all(not any(r["field_counts_and_witnesses"][str(FIELDS[0])]["complete_slot_misses"][:2]) for r in reports)
    return {"schema": "mollu/batch-108/bridge-replay/v1", "raw_sha256": digest(raw_path),
            "fixture_sha256": digest(fixture_path), "draws": reports,
            "one_prime_transport_gate": primary,
            "full_source_and_transport_gate": primary and all(r["source_gate"] for r in reports),
            "projection_modulus": Q, "bridge_key_count": len(raw["draws"][0]["bridge_keys"]),
            "ring_switches_per_head": 2, "galois_switches_per_head": 4*13}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=archived(B102))
    parser.add_argument("--raw", type=Path, default=Path(str(B108)+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--require-transport", action="store_true")
    args = parser.parse_args()
    result = replay(args.fixture, args.raw, args.binary)
    emit(result)
    if args.require_transport and not result["one_prime_transport_gate"]:
        raise SystemExit("one-prime transport gate failed")


if __name__ == "__main__":
    main()
