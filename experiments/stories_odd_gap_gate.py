"""Replay the archived packed CKKS gate diagnostics and observed operation counts."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
import struct


ARCHIVE = Path("benchmarks/batch-089-two-token-lut.json")
FIXTURE = Path("benchmarks/batch-097-interleaved-cubic-fixture.json")
SCHEDULE = Path("benchmarks/batch-095-factored-gap-control.json")
RAW = Path("benchmarks/batch-105-packed-odd-gap-raw.json")
SOURCE = Path("experiments/quantized")
NAMES = ("nominal", "tuned")
SOURCES = ("go.sum", "stories_odd_gap_gate_test.go", "stories_ffn_ckks_test.go", "stories_masked_multivalue_test.go")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def clenshaw(coefficients, x):
    previous, following = 0.0, 0.0
    for c in reversed(coefficients[1:]):
        previous, following = c + 2 * x * previous - following, previous
    return coefficients[0] + x * previous - following


def contract(pair, values, feature):
    return sum(row[feature] * (v - t) for row, v, t in zip(pair["head_weights"], values, pair["target"], strict=True))


def operation_summary(observation, n):
    operations = observation["operations"]
    counts = Counter(event["method"] for event in operations)
    relin = [min(op["left_level"], op.get("right_level", op["left_level"])) for op in operations
             if op["method"] in {"mul_relin", "relin"}]
    rescale = [op for op in operations if op["method"] == "rescale"]
    return {
        "ciphertext_products": counts["mul_relin"] + counts["mul_raw"],
        "coefficient_products": counts["coefficient_mul_then_add"],
        "relinearizations": len(relin), "relinearization_input_levels": relin,
        "rescale_calls": len(rescale),
        "eager_square_output_levels": [e["out_level"] for e in rescale[:5]],
        "eager_square_log2_scales": [e["out_log2_scale"] for e in rescale[:5]],
        "modeled_switch_words_at_observed_levels": sum(2 * n * (level + 1) * (level + 2) for level in relin),
    }


def report(raw, binary):
    reference = json.loads(ARCHIVE.read_bytes())
    fixture = json.loads(FIXTURE.read_bytes())
    schedule = json.loads(SCHEDULE.read_bytes())["stock_odd_degree47"]
    source = json.loads(raw.read_bytes())
    prefix = reference["counterfactual_raw_cap_comparison"]
    assert source["schema"] == "mollu/batch-105/packed-odd-gap/v1"
    assert source["archive_sha256"] == digest(ARCHIVE) == fixture["b089_sha256"]
    assert source["fixture_sha256"] == digest(FIXTURE)
    assert source["source_sha256"] == {name: digest(SOURCE / name) for name in SOURCES}
    if binary:
        assert source["binary_sha256"] == digest(binary)
    assert source["q"] == prefix["hypothetical_q_for_native"] and source["p"] == [prefix["ordinary_one_p"]]
    assert (source["input_level"], source["target_output_level"], source["target_log2_scale"]) == (19, 13, 34)
    assert (source["ring_degree"], source["slots"], source["relin_level_q"], source["relin_level_p"]) == (32768, 16384, 20, 0)
    assert source["serialized_relin_bytes"] > 2 * 32768 * 21 * 22 * 8
    assert source["gomaxprocs"] == 2 and source["gogc"] == "100"
    rows = reference["selected_ckks"]["coefficients"]
    radii = reference["selected_ckks"]["radii"]
    coefficient_digest = sha256(b"".join(struct.pack("<d", c) for row in rows for c in row)).hexdigest()
    assert coefficient_digest == reference["selected_ckks"]["coefficients_sha256_f64le"]
    gaps = {p["label"]: p["gap_word"] for p in fixture["probes"]}
    observations = iter(source["observations"])
    output = {name: [] for name in NAMES}
    expected_products = schedule["ct_products_including_value"] - 1
    expected_relin = [level for _, level in schedule["relinearization_levels"][:-1]]
    q_logs = [math.log2(q) for q in source["q"]]
    tuned_log = (34 + sum(2 ** (l - 15) * q_logs[l] for l in range(15, 20))) / 32
    for i, pair in enumerate(fixture["model_pairs"]):
        fit = [clenshaw(c, math.ldexp(gaps[label], -40) / r)
               for c, r, label in zip(rows, radii, pair["probes"], strict=True)]
        for arm in NAMES[i % 2:] + NAMES[:i % 2]:
            o = next(observations)
            assert o["tokens"] == pair["tokens"] and o["arm"] == arm
            log_scale = 34 if arm == "nominal" else tuned_log
            assert abs(o["input_log2_scale"] - log_scale) < 1e-10
            assert o["online_process_cpu_ns"] > 0 and o["online_wall_ns"] > 0
            summary = operation_summary(o, source["ring_degree"])
            squares = summary["eager_square_output_levels"]
            assert squares == [18, 17, 16, 15, 14][:len(squares)]
            for l, log2 in zip(range(19, 19-len(squares), -1), summary["eager_square_log2_scales"], strict=True):
                log_scale = 2 * log_scale - q_logs[l]
                assert abs(log_scale - log2) < 1e-8
            if not o.get("evaluator_error"):
                assert len(squares) == 5
                assert o["output_layout_pass"] == (o["output_level"] == 13 and o["output_degree"] == 1 and o["output_log2_scale"] == 34)
                assert abs(max(abs(contract(pair, fit, j)) for j in range(64)) - o["clear_fit_feature_max_abs_error"]) < 1e-14
                assert 0 <= o["worst_feature"] < 64 and 0 <= o["worst_replica"] < 2048
                worst = [complex(*v) for v in o["worst_replica_heads"]]
                assert abs(abs(contract(pair, worst, o["worst_feature"])) - o["trusted_feature_max_abs_error"]) < 1e-14
                assert o["trusted_feature_pass"] == (o["output_layout_pass"] and o["trusted_feature_max_abs_error"] <= reference["gate"])
            else:
                assert not o["trusted_feature_pass"]
            output[arm].append({**summary, "tokens": o["tokens"],
                                "trusted_feature_max_abs_error": o["trusted_feature_max_abs_error"],
                                "trusted_feature_pass": o["trusted_feature_pass"],
                                "online_process_cpu_ns": o["online_process_cpu_ns"],
                                "online_wall_ns": o["online_wall_ns"],
                                "matches_modeled_gate": (summary["ciphertext_products"] == expected_products
                                                         and summary["relinearization_input_levels"] == expected_relin
                                                         and summary["coefficient_products"] == schedule["linear_coefficient_multiplications"]),
                                "evaluator_error": o.get("evaluator_error")})
    assert next(observations, None) is None
    return {"schema": "mollu/batch-105/packed-odd-gap-replay/v1", "raw_sha256": digest(raw),
            "source_sha256": digest(Path(__file__)), "expected_gate_products_excluding_value": expected_products,
            "expected_relin_levels_excluding_value": expected_relin,
            "median_diagnostic_process_cpu_ns": {arm: median(o["online_process_cpu_ns"] for o in rows)
                                                 for arm, rows in output.items()},
            "serialized_relin_bytes": source["serialized_relin_bytes"], "arms": output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(report(args.raw, args.binary), allow_nan=False, sort_keys=True, indent=2) + "\n"
    if args.verify:
        if args.verify.read_text() != encoded:
            raise ValueError("packed CKKS gate replay differs from the archived receipt")
        print("Batch 105 packed CKKS gate verified")
    else:
        print(encoded, end="")
