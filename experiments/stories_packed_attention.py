"""Replay the encrypted CKKS attention cut through the projected output."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
B089 = BENCH / "batch-089-two-token-lut.json"
B097 = BENCH / "batch-097-interleaved-cubic-fixture.json"
B102 = BENCH / "batch-102-categorical-cubic-fixture.json"
B109 = BENCH / "batch-109-modular-value-fixture.json"
B110 = BENCH / "batch-110-packed-attention"
SOURCES = ("go.sum", "stories_packed_attention_test.go", "stories_odd_gap_gate_test.go",
           "stories_ffn_ckks_test.go", "stories_masked_multivalue_test.go")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def replay(raw_path, binary=None):
    archive, paired, raw = (json.loads(path.read_bytes()) for path in (B089, B109, raw_path))
    basis = archive["counterfactual_raw_cap_comparison"]
    expected = {
        "schema": "mollu/batch-110/packed-attention/v1", "b089_sha256": digest(B089),
        "b097_sha256": digest(B097), "b102_sha256": digest(B102), "b109_sha256": digest(B109),
        "params_q": basis["hypothetical_q_for_native"], "params_p": [basis["ordinary_one_p"]],
        "ring_degree": 32768, "slots": 16384, "rotations": [512, 1024, 2048],
        "relin_cap": 19, "rotation_cap": 12, "target_log2_scale": 34,
        "gomaxprocs": 2, "gogc": "100", "gomemlimit": "2500MiB",
        "sources_sha256": {name: digest(ROOT/"experiments/quantized"/name) for name in SOURCES},
    }
    if any(raw.get(key) != value for key, value in expected.items()) or (binary and raw["binary_sha256"] != digest(binary)):
        raise ValueError("detached packed CKKS profile")
    if raw["galois_elements"] != [pow(5, shift, 2*raw["ring_degree"]) for shift in raw["rotations"]]:
        raise ValueError("unexpected rotation identifiers")
    observations = raw["observations"]
    if [(o["draw"], o["packet"]) for o in observations] != [(0, 0), (0, 1), (1, 1), (1, 0)]:
        raise ValueError("wrong packet pairing, balance or sample count")
    bank_hashes = {draw: {row["key_sha256"] for row in observations if row["draw"] == draw} for draw in (0, 1)}
    if (bank_hashes[0] == bank_hashes[1] or any(len(hashes) != 1 for hashes in bank_hashes.values())
            or any(len(row["key_sha256"]) != 64 for row in observations)
            or len({row["serialized_bank_bytes"] for row in observations}) != 1):
        raise ValueError("incorrect key draw or bank size")
    outcomes = []
    for row in observations:
        draw, packet = row["draw"], row["packet"]
        if (row["checked_slots"] != raw["slots"] or row["degree"] != 1 or row["level"] != 12
                or row["scale"] != 34 or len(row["per_lane_worst"]) != 8 or not row["output_gate"]
                or min(row["online_wall_ns"], row["online_process_cpu_ns"], row["output_wire_bytes"]) <= 0):
            raise ValueError("failed output or timing contract")
        pairs = paired["cases"][draw]
        actual = []
        for lane, witness in enumerate(row["per_lane_worst"]):
            slot = witness["slot"]
            if not 0 <= slot < raw["slots"] or slot % 8 != lane:
                raise ValueError("lane witness outside the declared slot family")
            reference = pairs[lane if packet == 0 else 8]["real_target"][(slot//8) % 64]
            real, imaginary = witness["decoded"]
            error = math.hypot(real-reference, imaginary)
            if not math.isfinite(error) or abs(error-witness["complex_error"]) > 1e-15:
                raise ValueError("complex witness did not replay")
            actual.append(error)
        peak = max(actual)
        if abs(peak-row["complex_max_abs_error"]) > 1e-15 or peak > archive["gate"]:
            raise ValueError("complex gate failed")
        events = row["operations"]
        products = sum(e["method"] in ("mul_raw", "mul_relin") and "right_level" in e for e in events)
        relins = sum(e["method"] in ("mul_relin", "relin") for e in events)
        rescales = sum(e["method"] == "rescale" for e in events)
        if [products, relins, rescales] != [14, 12, 15] or [e["method"] for e in events[-2:]] != ["mul_relin", "rescale"]:
            raise ValueError("output did not traverse the frozen evaluator and value product")
        outcomes.append({"draw": draw, "packet": packet, "complete_max_complex_error": row["complex_max_abs_error"],
                         "process_cpu_ns": row["online_process_cpu_ns"], "allocated_bytes": row["online_allocated_bytes"]})
    return {"schema": "mollu/batch-110/packed-attention-replay/v1", "raw_sha256": digest(raw_path), "outcomes": outcomes,
            "sample_count": len(outcomes), "independent_keys": len(bank_hashes), "all_contracts_pass": True,
            "ciphertext_products": products, "relinearizations": relins, "rescales": rescales, "rotations": 3,
            "unique_serialized_bank_bytes": observations[0]["serialized_bank_bytes"],
            "output_wire_bytes": observations[0]["output_wire_bytes"],
            "median_cpu_ns": median(row["process_cpu_ns"] for row in outcomes),
            "maximum_complex_error": max(row["complete_max_complex_error"] for row in outcomes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path(str(B110)+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(replay(args.raw, args.binary), indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.verify:
        if args.verify.read_text() != encoded:
            raise ValueError("archived packed CKKS replay differs")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
