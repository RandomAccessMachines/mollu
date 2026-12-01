"""Summarize recorded Go fixture samples without timing or re-running them."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import median


def summarize(bench, validate):
    header, groups = {}, defaultdict(list)
    for line in bench.read_text().splitlines():
        if line.startswith(("goos: ", "goarch: ", "cpu: ", "pkg: ")):
            key, value = line.split(": ", 1)
            header[key] = value
        if line.startswith("BenchmarkTransformRefresh/"):
            name, iterations, *values = line.split()
            stats = dict(zip(values[1::2], map(float, values[::2])))
            stats["iterations"] = int(iterations)
            groups[name.split("/", 1)[1]].append(stats)
    if len(groups) != 8 or any(not rows for rows in groups.values()):
        raise SystemExit("expected full and tail measurements for both shapes and variants")
    result = {}
    for name, rows in groups.items():
        summary = {metric: median(row[metric] for row in rows) for metric in rows[0]}
        times = [row["ns/op"] for row in rows]
        summary.update({
            "timed_samples": len(rows),
            "ns/op_range": [min(times), max(times)],
            "useful_slots/s": 128 * 1e9 / summary["ns/op"],
        })
        result[name] = summary

    validate_text = validate.read_text()
    profile = re.search(r"N=(\d+) Q=\[(.+?)\] P=\[(.+?)\] bootstrapDepth=(\d+)", validate_text)
    runs = re.findall(
        r"worst_slot_errors separate/fused full=\[([\de.+-]+) ([\de.+-]+)\] "
        r"tail=\[([\de.+-]+) ([\de.+-]+)\] fused_retained=([\de.+-]+)",
        validate_text,
    )
    if not profile or not runs or len(runs) % 2 or "FAIL" in validate_text:
        raise SystemExit("missing or failing validation run")
    errors = {}
    for i, label in enumerate(("aligned", "expanding")):
        maxima = [max(field) for field in zip(*(map(float, row) for row in runs[i::2]))]
        errors[label] = dict(zip(
            ("separate_full", "fused_full", "separate_tail", "fused_tail", "fused_retained"), maxima,
        ))
    return {
        "host": header,
        "security": "Unestimated deliberately small profile, shared by both paths",
        "reduction": "Median of repeated Go ns/op sample means. The ranges are sample means.",
        "profile": {
            "ring_degree": int(profile[1]),
            "Q": list(map(int, profile[2].split())),
            "P": list(map(int, profile[3].split())),
            "bootstrap_depth": int(profile[4]),
            "normalized_level": 2,
            "fused_level_before_normalization": 3,
        },
        "correctness": {
            "repetitions_per_shape": len(runs) // 2,
            "profiles_per_repetition": 4,
            "tolerance": 1e-5,
            "worst_absolute_errors": errors,
        },
        "measurements": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bench", type=Path)
    parser.add_argument("validate", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.bench, args.validate), indent=2))


if __name__ == "__main__":
    main()
