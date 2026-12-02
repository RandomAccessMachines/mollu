"""Replay paired Batch 046 timings while retaining failed accuracy gates."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


def summarize(path):
    receipt = json.loads(Path(path).read_text())
    if receipt["schema"] != "mollu/batch-046-two-stage-timing/v1":
        raise ValueError("unexpected timing receipt schema")
    groups = defaultdict(lambda: defaultdict(list))
    for block in receipt["observations"]:
        groups[block["queries"], block["feature_sets"]][block["profile"]].append(block)
    result = []
    for (queries, sets), profiles in sorted(groups.items()):
        comparison = {"queries": queries, "feature_sets": sets}
        arms, rows, valid = {}, {}, True
        for name, blocks in sorted(profiles.items()):
            blocks = sorted(blocks, key=lambda block: block["key_block"])
            if [b["key_block"] for b in blocks] != list(range(4)):
                raise ValueError("each arm needs the four prescribed key blocks")
            rows[name] = [sample for block in blocks for sample in block["samples"]]
            expected_count = 8 if queries == 1 else 4
            if any(len(b["samples"]) != expected_count for b in blocks):
                raise ValueError("incorrect observation count")
            failed = [{"key_block": b["key_block"], "sample": j - 1, "reason": s.get("failure", "missing"),
                       "hidden_error": s["maximum_hidden_raw_error"], "output_error": s["maximum_output_raw_error"]}
                      for b in blocks for j, s in enumerate([b["warmup"], *b["samples"]]) if not s["passed"]]
            if len(failed) == 0 and not all(b["accuracy_gate"] for b in blocks):
                raise ValueError("sample eligibility disagrees with key-block gate")
            valid = valid and not failed
            samples = rows[name]
            first = blocks[0]
            wire = {s["input_serialized_bytes"] + s["output_serialized_bytes"] for s in samples}
            key_bytes = {b["key_bank_bytes"] for b in blocks}
            if len(wire) != 1 or len(key_bytes) != 1:
                raise ValueError("wire or evaluation bank changed within an arm")
            arms[name] = {"q": first["q"], "p": first["p"], "plaintext_modulus": first["t"],
                          "input_output_bytes": next(iter(wire)), "evaluation_bank_bytes": next(iter(key_bytes)),
                          "median_online_ns": median(s["first_stage_ns"] + s["second_stage_ns"] for s in samples),
                          "median_complete_ns": median(s["complete_ns"] for s in samples),
                          "median_setup_ns": median(b["setup_ns"] for b in blocks),
                          "median_loop_alloc_bytes_per_observation": median(
                              b["sample_loop_alloc_bytes"] / expected_count for b in blocks),
                          "median_loop_cpu_ns_per_observation": median(
                              b["sample_loop_process_cpu_ns"] / expected_count for b in blocks),
                          "observations": len(samples), "failed": failed,
                          "maximum_timed_output_error": max(s["maximum_output_raw_error"] for s in samples)}
        comparison.update({"arms": arms, "paired_accuracy_gate": valid and len(arms) == 2})
        if comparison["paired_accuracy_gate"]:
            exact, approx = [rows[name] for name in sorted(rows)]
            complete_ratios = [a["complete_ns"] / b["complete_ns"] for a, b in zip(exact, approx, strict=True)]
            online_ratios = [(a["first_stage_ns"] + a["second_stage_ns"]) / (b["first_stage_ns"] + b["second_stage_ns"])
                             for a, b in zip(exact, approx, strict=True)]
            comparison.update({"paired_median_complete_bgv_over_ckks": median(complete_ratios),
                               "paired_complete_range": [min(complete_ratios), max(complete_ratios)],
                               "paired_complete_block_medians": [median(complete_ratios[i:i + expected_count])
                                                                 for i in range(0, len(complete_ratios), expected_count)],
                               "paired_median_online_bgv_over_ckks": median(online_ratios)})
        result.append(comparison)
    return {"source": str(path), "model_sha256": receipt["model_sha256"], "comparisons": result,
            "excluded_geometries": receipt["excluded_geometries"] or []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", nargs="+")
    args = parser.parse_args()
    print(json.dumps([summarize(path) for path in args.receipts], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
