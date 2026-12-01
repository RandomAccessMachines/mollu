"""Extract all samples from the batch 002 matrix Go JSONL transcript."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
from statistics import median

BENCH_PREFIX = "BenchmarkBatch002MatrixAttention/"
TEST_PREFIX = "TestBatch002MatrixAttention/"


def summarize(source):
    host = {}
    timing = defaultdict(list)
    errors = defaultdict(list)
    profiles = {}
    draws = defaultdict(int)
    for line in source.read_text().splitlines():
        event = json.loads(line)
        if event.get("Action") == "fail":
            raise ValueError(f"failed Go run: {event.get('Test', event['Package'])}")
        output = event.get("Output", "").strip()
        test = event.get("Test", "")
        if output.startswith(("goos: ", "goarch: ", "cpu: ", "pkg: ")):
            key, value = output.split(": ", 1)
            host[key] = value
        if output.startswith(BENCH_PREFIX) and " ns/op" in output:
            name, iterations, elapsed, _, allocated, _, allocations, _ = output.split()
            timing[name[len(BENCH_PREFIX):]].append({
                "iterations": int(iterations), "ns_per_op": int(elapsed),
                "allocated_bytes_per_op": int(allocated), "allocations_per_op": int(allocations),
            })
        if test.startswith(TEST_PREFIX):
            name = test[len(TEST_PREFIX):]
            profile = re.search(r"N=(\d+) Q=\[(.*?)\] P=\[(.*?)\] slots=(\d+) key_caps=map\[(.*?)\] key_bytes=(\d+) cache_coeff_bytes=(\d+)", output)
            if profile:
                n, q, p, slots, caps, keys, cache = profile.groups()
                profile = {
                    "ring_degree": int(n), "Q": list(map(int, q.split())), "P": list(map(int, p.split())),
                    "packed_slots": int(slots), "galois_rotation_max_Q_levels": {
                        offset: int(level) for offset, level in (entry.split(":") for entry in caps.split())
                    },
                    "evaluation_key_set_wire_bytes": int(keys), "persistent_kv_coeff_bytes": int(cache),
                }
                if name in profiles and profiles[name] != profile:
                    raise ValueError(f"parameters changed for {name}")
                profiles[name] = profile
                draws[name] += 1
            match = re.search(r"active_rows=(\d+) max_slot_errors\(score,value\) aligned=\(([^,]+),([^\)]+)\) shifted=\(([^,]+),([^\)]+)\)", output)
            if match:
                active, score, value, shifted_score, shifted_value = match.groups()
                errors[name].append({
                    "active_cache_rows": int(active), "positioned_score": float(score),
                    "positioned_value": float(value), "shifted_score": float(shifted_score),
                    "shifted_value": float(shifted_value),
                })
    if len(profiles) != 3 or len(timing) != 12 or any(len(rows) != 5 for rows in timing.values()):
        raise ValueError("incomplete 3-profile, 4-variant, 5-sample matrix run")
    if any(draws[name] != 5 or len(errors[name]) != 15 for name in profiles):
        raise ValueError("incomplete correctness draws")
    return {
        "host": host,
        "go_version": "go1.25.2",
        "lattigo_version": "v6.2.0",
        "gomaxprocs": 1,
        "security": "Same unestimated parameters across CKKS profiles. No parameter matching to GL.",
        "physical_cache": "Word bytes of the live degree-one K and V ciphertext coefficients at level 3.",
        "evaluation_key_set": "Full required key union across both append positions plus contractions, with capped rotation levels.",
        "sampling": "Raw Go run means and medians over five runs per case. The timer uses already-encrypted operands and reusable evaluator instances. It includes each case's output allocations and excludes key generation, encryption, decryption and benchmark correctness checks.",
        "tolerance_max_absolute_slot_error": 1e-5,
        "profiles": profiles,
        "errors": errors,
        "timings": {
            name: {"median": {metric: median(row[metric] for row in rows) for metric in rows[0] if metric != "iterations"},
                   "samples": rows}
            for name, rows in timing.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.source), indent=2))


if __name__ == "__main__":
    main()
