"""Replay paired statistics and verify ordering in Batch 010 raw kernel reports."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median, quantiles


def spread(values):
    low, _, high = quantiles(values, n=4, method="inclusive")
    return [min(values), low, median(values), high, max(values)]


def pairs(profiles, left, right):
    paired, blocks = [], {}
    for p in profiles:
        indices = {(c["policy"], c["mode"]): i for i, c in enumerate(p["cases"])}
        first, second = indices[left], indices[right]
        trials = p["trials"]
        observed = defaultdict(dict)
        for sample in p["timings"]:
            order = trials[sample["trial"]]["candidate_order"]
            if order[sample["position"]] != sample["case_index"]:
                raise ValueError("sample position disagrees with recorded trial order")
            row = observed[sample["trial"]]
            if sample["case_index"] in row:
                raise ValueError("duplicate sample")
            row[sample["case_index"]] = sample["wall_ns"]
        results = []
        for i in range(0, len(trials), 2):
            a, b = trials[i:i + 2]
            if a["candidate_order"] != b["candidate_order"][::-1]:
                raise ValueError("unbalanced reverse pair")
        for trial, item in enumerate(trials):
            order = item["candidate_order"]
            if (
                item["key_id"] != p["key_id"] or item["trial"] != trial or
                sorted(order) != list(range(len(indices))) or len(observed[trial]) != len(indices)
            ):
                raise ValueError("incomplete or unpaired trial")
            times = observed[trial]
            results.append((times[first], times[second]))
        blocks[p["key_id"]] = median(b / a for a, b in results)
        paired.extend(results)

    diffs = [(b - a) / 1e6 for a, b in paired]
    ratios = [b / a for a, b in paired]
    return {
        "compared": [left, right],
        "paired_count": len(paired),
        "key_count": len(blocks),
        "marginal_medians_ms": [median(a for a, _ in paired) / 1e6, median(b for _, b in paired) / 1e6],
        "paired_difference_ms_min_q1_median_q3_max": spread(diffs),
        "paired_ratio_min_q1_median_q3_max": spread(ratios),
        "median_ratio_by_key": blocks,
        "second_faster_count": sum(b < a for a, b in paired),
    }


def analyze(path):
    data = json.loads(Path(path).read_text())
    profiles = defaultdict(list)
    for p in data["profiles"]:
        profiles[p["name"]].append(p)
        for case in p["cases"]:
            if not all("failure" not in check for check in case["input_checks"]):
                raise ValueError("benchmark reports a failed gate")
            calls = sum(case["observed_single_switch_limb_trace"].values())
            if calls != case["static_forward_and_inverse_ntt_limbs"]:
                raise ValueError("instrumented transform count disagrees with the static count")
    kept = "division-reuse-and-keep-q-ntt"
    result = {}
    for name, group in profiles.items():
        if name == "two-35":
            comparisons = [(("contiguous", kept), ("indexed", kept))]
        else:
            comparisons = [
                (("singleton", kept), ("greedy", kept)),
                (("greedy", "division-reference"), ("greedy", kept)),
                (("greedy", "reuse-and-keep-q-ntt"), ("greedy", kept)),
            ]
        checks = [entry for p in group for case in p["cases"] for entry in case["input_checks"]]
        result[name] = {
            "comparisons": [pairs(group, a, b) for a, b in comparisons],
            "maximum_sampled_complex_error": {
                scope: {metric: max(check[scope][metric] for check in checks)
                        for metric in ("max_absolute", "rms", "max_relative")}
                for scope in ("total", "incremental")
            },
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    print(json.dumps({Path(path).name: analyze(path) for path in args.paths}, indent=2))


if __name__ == "__main__":
    main()
