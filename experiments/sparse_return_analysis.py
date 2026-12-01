"""Verify and summarize the Batch 014 separate-process return experiment."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median, quantiles


def empirical_spread(values):
    low, _, high = quantiles(values, n=4, method="inclusive")
    return min(values), low, median(values), high, max(values)


def analyze(source):
    blocks = source["key_blocks"]
    names = ["original", "aggregate", "fresh", "one-prime-aggregate"]
    if len(blocks) != 4:
        raise ValueError("expected four independently sampled key blocks")
    if (source["log_n"], source["log_slots"], source["GOMAXPROCS"]) != (15, 7, 2):
        raise ValueError("wrong full-ring parameters or thread limit")
    positions = Counter()
    for block in blocks:
        index = block["independent_key_draw"]
        wanted = [names[(i + index) % 4] for i in (0, 1, 3, 2)]
        arms = block["arms_in_execution_order"]
        if [arm["arm"] for arm in arms] != wanted:
            raise ValueError("record does not follow the frozen Williams order")
        positions.update(zip(wanted, range(4), strict=True))
        if len(set(block["low_ciphertext_sha256"])) != 4:
            raise ValueError("unexpected repeated low input within a key draw")
        for arm in arms:
            header = arm["loaded_bank"]
            if header["q"] != source["q"] or header["active_end_indices"][-1] != len(source["q"]):
                raise ValueError("return basis or active extent changed")
            if header["p"] != ([72057594038321153] if arm["arm"] == names[3] else [72057594038321153, 786433]):
                raise ValueError("unexpected auxiliary basis")
            if header["resident_rows"] != (14 if arm["arm"] == names[0] else 1):
                raise ValueError("incorrect resident row count")
            if arm["arm"] == names[1] and not arm["equal_to_original_bank"]:
                raise ValueError("aggregate mismatch")
            if arm["warmups"] != 2 or [s["input_index"] for s in arm["samples"]] != list(range(4)):
                raise ValueError("unmatched online input observations")
            for measurement in arm["samples"]:
                if not 0 <= measurement["phase_error_linf"] <= measurement["phase_error_bound_ceil"]:
                    raise ValueError("invalid phase diagnostic")
    if len(positions) != 16 or set(positions.values()) != {1}:
        raise ValueError("arms do not each visit all four order positions")

    metrics = {}
    for name in names:
        records = [next(arm for arm in b["arms_in_execution_order"] if arm["arm"] == name) for b in blocks]
        samples = [s for row in records for s in row["samples"]]
        metrics[name] = {
            "online_ms_min_q1_median_q3_max": empirical_spread([s["online_ns"] / 1e6 for s in samples]),
            "serialized_bytes": sorted({arm["key_file_bytes"] for arm in records}),
            "raw_loaded_bytes": sorted({arm["loaded_key_residue_bytes"] for arm in records}),
            "post_gc_live_key_heap_delta_bytes_median": median([arm["post_gc_loaded_key_heap_delta_bytes"] for arm in records]),
            "worker_peak_online_rss_bytes_median": median([arm["peak_rss_through_online_bytes"] for arm in records]),
            "load_ms_median": median([arm["key_load_ns"] / 1e6 for arm in records]),
            "online_allocated_bytes_median": median([s["heap_allocated_bytes"] for s in samples]),
            "online_gc_count": sum(s["gc_cycles"] for s in samples),
            "phase_error_linf_median": median([s["phase_error_linf"] for s in samples]),
            "phase_error_linf_max": max(s["phase_error_linf"] for s in samples),
            "row_error_l1_median": median([arm["key_signal_error_l1"] for arm in records]),
            "row_error_linf_max": max(arm["key_signal_error_linf"] for arm in records),
        }

    comparisons = {}
    for before, after in [("original", "aggregate"), ("aggregate", "fresh"), ("one-prime-aggregate", "aggregate")]:
        ratios, strata = [], {"first": [], "second": []}
        draws, differences = {}, []
        for block in blocks:
            arms = block["arms_in_execution_order"]
            key_order = {a["arm"]: i for i, a in enumerate(arms)}
            values = {a["arm"]: [s["online_ns"] for s in a["samples"]] for a in arms}
            pair = [b / a for a, b in zip(values[before], values[after], strict=True)]
            differences.extend((b - a) / 1e6 for a, b in zip(values[before], values[after], strict=True))
            ratios.extend(pair)
            position = "first" if key_order[after] < key_order[before] else "second"
            strata[position].extend(pair)
            draws[str(block["independent_key_draw"])] = median(pair)
        comparisons[f"{after}/{before}"] = {
            "paired_count": len(ratios),
            "independent_draws": len(draws),
            "ratio_min_q1_median_q3_max": empirical_spread(ratios),
            "difference_ms_min_q1_median_q3_max": empirical_spread(differences),
            "median_ratio_by_draw": draws,
            "candidate_first_ratio_median": median(strata["first"]),
            "candidate_second_ratio_median": median(strata["second"]),
            "candidate_faster_count": sum(ratio < 1 for ratio in ratios),
        }

    return {"arms": metrics, "comparisons": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(json.loads(args.raw.read_text())), indent=2))


if __name__ == "__main__":
    main()
