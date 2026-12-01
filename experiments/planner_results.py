"""Combine planner validation and raw Go benchmark samples into one JSON record."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

PROFILE = re.compile(
    r"N=(\d+) Q=\[(.*?)\] P=\[(.*?)\] input_level=(\d+) output_level=(\d+) "
    r"scale=(\S+) full_key_bank_B=(\d+) by_level_galois_B=\[(.*?)\]"
)
VALIDATION = re.compile(
    r"variant=(\S+) rotations=(\d+) decompositions=(\d+) mod_down_polys=(\d+) masks=(\d+) key_demands=map\[(.*?)\] "
    r"key_bytes=(\d+) minimal_bank_bytes=(\d+) worst_error=(\S+) minimal_bank_error=(\S+)"
)


def summarize(timing, validation):
    host = {}
    samples = defaultdict(list)
    for line in timing.splitlines():
        if line.startswith(("goos: ", "goarch: ", "cpu: ", "pkg: ")):
            key, value = line.split(": ", 1)
            host[key] = value
        if line.startswith("BenchmarkBatch002Planner/"):
            name, iterations, *values = line.split()
            metrics = dict(zip(values[1::2], map(float, values[::2]), strict=True))
            samples[name.split("/", 1)[1].removesuffix("-1")].append(dict(iterations=int(iterations), **metrics))
    if not samples or any("FAIL" in text for text in (timing, validation)):
        raise ValueError("missing timings or failed run")

    fixtures = {}
    checks = defaultdict(list)
    fixture = None
    for line in validation.splitlines():
        if line.startswith("=== RUN   TestBatch002Planner/"):
            fixture = line.strip().split("/", 1)[1]
        if profile := PROFILE.search(line):
            degree, q, p, input_level, output_level, scale, bank, prices = profile.groups()
            fixtures[fixture] = {
                "ring_degree": int(degree),
                "Q": list(map(int, q.split())),
                "P": list(map(int, p.split())),
                "input_level": int(input_level),
                "output_level": int(output_level),
                "scale": float(scale),
                "allocated_common_key_bank_bytes": int(bank),
                "standalone_galois_bytes_by_level": list(map(int, prices.split())),
            }
        if match := VALIDATION.search(line):
            name, rotations, decomps, moddowns, masks, demand, keys, bank, error, slim_error = match.groups()
            checks[f"{fixture}/{name}"].append({
                "rotations": int(rotations),
                "decompositions": int(decomps),
                "mod_down_polynomials": int(moddowns),
                "mask_products": int(masks),
                "key_demands_by_offset": dict((int(k), int(level)) for k, level in
                                              (pair.split(":") for pair in demand.split())),
                "summed_serialized_keys_bytes": int(keys),
                "actual_minimal_bank_bytes": int(bank),
                "shared_bank_error": float(error),
                "minimal_bank_error": float(slim_error),
            })
    if samples.keys() != checks.keys():
        raise ValueError("benchmark and correctness variants differ")

    result = {}
    for name, rows in samples.items():
        result[name] = {
            "samples": rows,
            "median_ns_per_op": median(row["ns/op"] for row in rows),
            "ns_per_op_range": [min(row["ns/op"] for row in rows), max(row["ns/op"] for row in rows)],
            "median_allocated_bytes_per_op": median(row["B/op"] for row in rows),
            "validation": checks[name],
        }
    return {
        "host": host,
        "timing": "Single Go scheduler CPU, common pre-provisioned key bank and one warm input per shape. "
                  "Medians are over repeated Go sample means.",
        "validation": "Four complex vectors per fixture per repetition with the common bank, and an additional "
                      "vector with each minimally provisioned bank. Absolute slot-error tolerance 1e-7.",
        "security": "Unestimated reduced CPU profile. Minimal banks tested separately from timing.",
        "fixtures": fixtures,
        "measurements": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timing", type=Path)
    parser.add_argument("validation", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.timing.read_text(), args.validation.read_text()), indent=2))


if __name__ == "__main__":
    main()
